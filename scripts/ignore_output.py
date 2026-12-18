"""Exclude a dedicated output directory without staging or hiding project files."""

from contextlib import contextmanager
import os
import re
import stat

from artifacts import replace_atomic
from workspace import MANIFEST, git, linked, output_path, save_lock, within

ARCHIVE = re.compile(r"(?:\d{8}T\d{6}Z-[a-f0-9]{12}|legacy-[a-f0-9]{12}-[a-f0-9]{12})\Z")


def check_ignored(root, relative):
    result = git(root, "check-ignore", "--no-index", "--quiet", "--", f"{relative}/")
    if result is None or result.returncode not in {0, 1}:
        raise ValueError("Git could not verify the Project Insight output exclusion.")
    return result.returncode == 0


def require_dedicated_output(output, manifest, files):
    if not output.exists():
        return
    owned = {MANIFEST, *files, *manifest.get("manual_artifacts", {})} if manifest else set()
    pending = [output]
    while pending:
        for path in pending.pop().iterdir():
            relative = path.relative_to(output)
            parts = relative.parts
            archive = manifest and len(parts) > 1 and parts[0] == "history" and ARCHIVE.fullmatch(parts[1])
            if linked(path) or path.name.casefold() == ".git":
                raise ValueError(f"Cannot ignore output containing a linked path or repository: {relative.as_posix()!r}.")
            if path.is_dir():
                pending.append(path)
            elif not path.is_file() or (relative.as_posix() not in owned and not archive):
                raise ValueError(f"Cannot ignore output containing unrelated files: {relative.as_posix()!r}. "
                                 "Choose a dedicated Project Insight directory.")


def read_ignore(path):
    if linked(path) or (path.exists() and not path.is_file()):
        raise ValueError("The workspace .gitignore must be an ordinary file.")
    if not path.exists():
        return None, None
    return path.read_bytes(), stat.S_IMODE(path.stat().st_mode)


@contextmanager
def protect_output(root, output, manifest, files):
    ignore = root / ".gitignore"
    if within(ignore, output):
        raise ValueError("Choose a Project Insight output directory outside .gitignore.")
    repo = git(root, "rev-parse", "--is-inside-work-tree")
    if repo is None or repo.returncode or repo.stdout.strip() != b"true":
        if any(os.path.lexists(parent / ".git") for parent in (root, *root.parents)):
            raise ValueError("Git could not inspect this workspace. The output exclusion cannot be verified.")
        yield "git unavailable" if repo is None else "outside Git"
        return

    relative = output.relative_to(root).as_posix()
    with save_lock(ignore):
        output_path(root, {"output": relative})
        matching = "icase,literal" if os.name == "nt" else "literal"
        tracked = git(root, "ls-files", "--cached", "-z", "--", f":({matching}){relative}")
        if tracked is None or tracked.returncode:
            raise ValueError("Git could not check whether Project Insight output is tracked.")
        if tracked.stdout:
            raise ValueError(f"The output directory {relative!r} contains tracked files. Choose a dedicated output directory.")
        prior, mode = read_ignore(ignore)
        if check_ignored(root, relative):
            yield "already ignored"
            return
        require_dedicated_output(output, manifest, files)
        if prior is not None and not os.access(ignore, os.W_OK):
            raise ValueError("The workspace .gitignore is read-only.")
        original = prior if prior is not None else b""
        if b"\x00" in original:
            raise ValueError("The workspace .gitignore has an unsupported encoding.")
        newline = b"\r\n" if b"\r\n" in original else b"\n"
        pattern = "".join(f"\\{character}" if character in "\\*?[]" else character for character in relative)
        separator = newline if original and not original.endswith(b"\n") else b""
        updated = original + separator + f"/{pattern}/".encode("utf-8") + newline
        if read_ignore(ignore) != (prior, mode):
            raise ValueError("The workspace .gitignore changed during the save. Retry with the current file.")
        replace_atomic(ignore, updated, mode=mode)
        try:
            if not check_ignored(root, relative):
                raise ValueError("Git did not apply the new Project Insight output rule.")
            yield "added"
        except BaseException as error:
            current, current_mode = read_ignore(ignore)
            if current == updated and (mode is None or current_mode == mode):
                if prior is None:
                    ignore.unlink()
                else:
                    replace_atomic(ignore, prior, mode=mode)
            elif current != prior:
                raise OSError(f"{error} The workspace .gitignore also changed during the failed save. "
                              "Its current contents were preserved.") from error
            raise
