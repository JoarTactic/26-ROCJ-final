#!/usr/bin/env python3
# Author: Romero Cervantes Jorge Arturo
# License: MIT (see LICENSE in repository root)
import hashlib
import json
import os
import pwd
import shutil
import sys

VALID_EXTS = {".nes", ".sms", ".gg", ".pce", ".sgx", ".gba"}
IGNORE_DIRS = {"system volume information", "$recycle.bin", ".trashes", ".spotlight-v100", "__macosx"}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def unique_dest_path(dest_dir, filename):
    base, ext = os.path.splitext(filename)
    candidate = os.path.join(dest_dir, filename)
    counter = 2
    while os.path.exists(candidate):
        candidate = os.path.join(dest_dir, f"{base}_{counter}{ext}")
        counter += 1
    return candidate


def import_roms(src_dir, dest_dir, result_path, was_playing):
    os.makedirs(dest_dir, exist_ok=True)
    pi_pw = pwd.getpwnam("pi")
    pi_uid, pi_gid = pi_pw.pw_uid, pi_pw.pw_gid

    # 1. Indexar hashes SHA-256 de las ROMs ya existentes en la consola
    existing_hashes = set()
    for entry in os.listdir(dest_dir):
        full = os.path.join(dest_dir, entry)
        if not os.path.isfile(full):
            continue
        _, ext = os.path.splitext(entry)
        if ext.lower() in VALID_EXTS:
            try:
                existing_hashes.add(sha256_file(full))
            except OSError:
                pass

    imported = []
    duplicates = 0
    errors = 0

    # 2. Recorrer la memoria USB buscando ROMs compatibles
    for root, dirs, files in os.walk(src_dir):
        dirs[:] = [
            d for d in dirs
            if not d.startswith(".") and d.lower() not in IGNORE_DIRS
        ]
        for fname in sorted(files):
            if fname.startswith("."):
                continue
            _, ext = os.path.splitext(fname)
            if ext.lower() not in VALID_EXTS:
                continue

            src_path = os.path.join(root, fname)
            try:
                digest = sha256_file(src_path)
            except OSError:
                errors += 1
                continue

            if digest in existing_hashes:
                duplicates += 1
                continue

            dest_path = unique_dest_path(dest_dir, fname)
            tmp_path = dest_path + ".importing"
            try:
                shutil.copy2(src_path, tmp_path)
                os.chown(tmp_path, pi_uid, pi_gid)
                os.chmod(tmp_path, 0o644)
                os.replace(tmp_path, dest_path)
                existing_hashes.add(digest)
                imported.append(os.path.basename(dest_path))
            except OSError:
                errors += 1
                if os.path.exists(tmp_path):
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass

    os.sync()

    summary = {
        "imported": len(imported),
        "duplicates": duplicates,
        "errors": errors,
        "was_playing": was_playing,
        "files": imported[:10],
    }

    tmp_res = result_path + ".tmp"
    with open(tmp_res, "w") as f:
        json.dump(summary, f)
    os.chown(tmp_res, pi_uid, pi_gid)
    os.chmod(tmp_res, 0o664)
    os.replace(tmp_res, result_path)


if __name__ == "__main__":
    if len(sys.argv) < 5:
        sys.exit(1)
    import_roms(
        src_dir=sys.argv[1],
        dest_dir=sys.argv[2],
        result_path=sys.argv[3],
        was_playing=(sys.argv[4] == "1"),
    )
