"""VM access operations; compatible with the existing CentOS 7 Python 2.7."""

import base64
import hashlib
import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile

ENGINEER = "fintrace-engineer"
TARGET = "192.168.100.128"
BACKUP = "/root/fintrace-vm-access-20261009-v2"
KEYS = "/root/.ssh/authorized_keys"
CONFIG = "/etc/ssh/sshd_config"
MARKER = "# fintrace-vm-access-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def call(args, data=None):
    environment = dict(os.environ)
    environment["LC_ALL"] = "C"
    proc = subprocess.Popen(
        args,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    out, err = proc.communicate(data)
    return {
        "exit": proc.returncode,
        "stdout": out.decode("utf-8", "replace").strip(),
        "stderr": err.decode("utf-8", "replace").strip(),
    }


def checked(args):
    result = call(args)
    if result["exit"] != 0:
        raise RuntimeError("command_failed: " + args[0])
    return result


def filter_key(data, key_type, blob):
    kept, removed = [], 0
    for line in data.splitlines(True):
        text = line.decode("utf-8", "replace").strip()
        matched = False
        if text and not text.startswith("#"):
            lexer = shlex.shlex(text, posix=True)
            lexer.whitespace_split = True
            lexer.commenters = ""
            try:
                for token in lexer:
                    if token.startswith(("ssh-", "ecdsa-sha2-", "sk-")):
                        matched = token == key_type and next(lexer) == blob
                        break
            except (ValueError, StopIteration):
                pass
        if matched:
            removed += 1
        else:
            kept.append(line)
    return b"".join(kept), removed


def hardened_config(data):
    if MARKER.encode("ascii") in data:
        raise ValueError("already_managed")
    lines = data.splitlines(True)
    first_match = len(lines)
    for index, line in enumerate(lines):
        parts = line.strip().split()
        if parts and parts[0].lower() == b"match":
            first_match = index
            break
    policy = (
        "\nMatch User root\n    PermitRootLogin no\n"
        "Match User fintrace-engineer\n"
        "    AllowTcpForwarding no\n    AllowAgentForwarding no\n"
        "    X11Forwarding no\n    PermitTunnel no\n"
        "    PasswordAuthentication no\n"
    ).encode("ascii")
    return (
        (MARKER + "\nPermitRootLogin no\n").encode("ascii")
        + b"".join(lines[:first_match])
        + policy
        + b"".join(lines[first_match:])
    )


def no_symlinks(path):
    current = os.path.abspath(path)
    while current != os.path.dirname(current):
        if os.path.islink(current):
            raise ValueError("symlink_path")
        current = os.path.dirname(current)


def read_root_file(path):
    no_symlinks(path)
    value = os.lstat(path)
    if not stat.S_ISREG(value.st_mode) or value.st_uid != 0 or value.st_mode & 0o077:
        raise ValueError("unsafe_root_file")
    with open(path, "rb") as stream:
        return stream.read()


def atomic_write(path, data, uid=0, gid=0, expected=None):
    no_symlinks(path)
    if expected is not None and digest(read_root_file(path)) != expected:
        raise ValueError("input_changed")
    descriptor, temporary = tempfile.mkstemp(prefix=".p3-access-", dir=os.path.dirname(path))
    try:
        with os.fdopen(descriptor, "wb") as stream:
            os.fchmod(stream.fileno(), 0o600)
            os.fchown(stream.fileno(), uid, gid)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.rename(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def root_guard(request):
    if not hasattr(os, "geteuid") or os.geteuid() != 0:
        raise ValueError("owner_root_required")
    connection = os.environ.get("SSH_CONNECTION", "").split()
    if len(connection) != 4 or connection[2] != TARGET:
        raise ValueError("wrong_target")
    if request.get("owner_console_confirmed") is not True:
        raise ValueError("owner_recovery_required")


def identity():
    import grp
    import pwd

    account = pwd.getpwnam(ENGINEER)
    groups = [group.gr_name for group in grp.getgrall() if ENGINEER in group.gr_mem]
    groups.append(grp.getgrgid(account.pw_gid).gr_name)
    if account.pw_uid == 0 or any(name in groups for name in ("root", "wheel", "sudo", "docker")):
        raise ValueError("privileged_engineer")
    return {"user": ENGINEER, "uid": account.pw_uid, "gid": account.pw_gid, "groups": groups}


def probe():
    who = identity()
    if os.geteuid() != who["uid"]:
        raise ValueError("probe_requires_engineer")
    paths = [
        "/root/fintrace-p3-holdout",
        "/root/fintrace-p3-holdout/owner.env",
        "/root/fintrace-p3-holdout/runner.env",
        "/var/run/docker.sock",
        "/var/lib/docker/volumes/fintrace_p3_holdout_pgdata/_data",
        BACKUP,
    ]
    access = {path: os.access(path, os.R_OK) for path in paths}
    sudo = call(["sudo", "-n", "true"])
    docker = call(["docker", "version", "--format", "{{.Server.Version}}"])
    denied = (
        not any(access.values())
        and sudo["exit"] != 0
        and docker["exit"] != 0
        and "permission denied" in docker["stderr"].lower()
    )
    return {
        "identity": who,
        "path_readable": access,
        "sudo": sudo,
        "docker": docker,
        "denial_checks_passed": denied,
    }


def private_metadata():
    paths = [
        "/root/fintrace-p3-holdout",
        "/root/fintrace-p3-holdout/owner.env",
        "/root/fintrace-p3-holdout/runner.env",
    ]
    permissions = {}
    for path in paths:
        value = os.lstat(path)
        permissions[path] = {
            "uid": value.st_uid,
            "gid": value.st_gid,
            "mode": oct(stat.S_IMODE(value.st_mode)),
        }
    container = checked(
        [
            "docker",
            "inspect",
            "--format",
            "{{json .State.Health.Status}} {{json .HostConfig.PortBindings}} {{json .Mounts}}",
            "fintrace-p3-holdout-postgres",
        ]
    )
    statement = (
        "BEGIN READ ONLY; SET LOCAL statement_timeout='8s'; "
        "SELECT json_build_object('revision',(SELECT version_num FROM public.alembic_version),"
        "'documents',(SELECT count(*) FROM public.documents),"
        "'chunks',(SELECT count(*) FROM public.chunks),"
        "'facts',(SELECT count(*) FROM public.facts),"
        "'embeddings',(SELECT count(*) FROM public.chunk_embeddings)); ROLLBACK;"
    )
    database = call(
        [
            "docker",
            "exec",
            "-i",
            "fintrace-p3-holdout-postgres",
            "psql",
            "-X",
            "-qAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "fintrace_holdout_owner",
            "-d",
            "fintrace_p3_holdout",
        ],
        statement.encode("ascii"),
    )
    if database["exit"] != 0:
        raise RuntimeError("metadata_query_failed")
    return {
        "permissions": permissions,
        "container": container["stdout"],
        "database": json.loads(database["stdout"]),
    }


def prepare(request):
    import pwd

    root_guard(request)
    original_keys = read_root_file(KEYS)
    original_config = read_root_file(CONFIG)
    key_type, blob = request["key_type"], request["key_blob"]
    if key_type != "ssh-ed25519" or not blob or any(char.isspace() for char in blob):
        raise ValueError("invalid_public_key")
    if not base64.b64decode(blob):
        raise ValueError("invalid_public_key")
    filtered, count = filter_key(original_keys, key_type, blob)
    if count < 1:
        raise ValueError("engineering_root_key_missing")
    private_before = private_metadata()
    root_policy_before = effective("root")
    try:
        pwd.getpwnam(ENGINEER)
    except KeyError:
        pass
    else:
        raise ValueError("existing_account_not_overwritten")
    no_symlinks(BACKUP)
    os.mkdir(BACKUP, 0o700)
    atomic_write(BACKUP + "/authorized_keys.before", original_keys)
    atomic_write(BACKUP + "/sshd_config.before", original_config)
    candidate = hardened_config(original_config)
    atomic_write(BACKUP + "/sshd_config.candidate", candidate)
    checked(["/usr/sbin/sshd", "-t", "-f", BACKUP + "/sshd_config.candidate"])
    checked(["useradd", "--create-home", "--user-group", "--shell", "/bin/bash", ENGINEER])
    who = identity()
    ssh_dir = "/home/" + ENGINEER + "/.ssh"
    no_symlinks(ssh_dir)
    os.mkdir(ssh_dir, 0o700)
    os.chown(ssh_dir, who["uid"], who["gid"])
    public_line = (
        "no-agent-forwarding,no-port-forwarding,no-X11-forwarding,no-user-rc "
        + key_type
        + " "
        + blob
        + " fintrace-engineer\n"
    )
    atomic_write(ssh_dir + "/authorized_keys", public_line.encode("ascii"), who["uid"], who["gid"])
    checked(["restorecon", "-R", ssh_dir])
    receipt = {
        "stage": "prepared_not_revoked",
        "identity": who,
        "keys_before_sha256": digest(original_keys),
        "config_before_sha256": digest(original_config),
        "config_candidate_sha256": digest(candidate),
        "keys_after_sha256": digest(filtered),
        "root_key_occurrences": count,
        "key_type": key_type,
        "key_blob": blob,
        "private_before": private_before,
        "root_policy_before": root_policy_before,
    }
    atomic_write(BACKUP + "/prepared.json", json.dumps(receipt).encode("ascii"))
    public = dict(receipt)
    public.pop("key_blob")
    return public


def effective(user):
    result = checked(
        ["/usr/sbin/sshd", "-T", "-C", "user=" + user + ",host=localhost,addr=192.168.100.1"]
    )
    wanted = (
        "permitrootlogin",
        "allowtcpforwarding",
        "allowagentforwarding",
        "x11forwarding",
        "permittunnel",
        "passwordauthentication",
        "challengeresponseauthentication",
    )
    return dict(
        line.split(None, 1) for line in result["stdout"].splitlines() if line.split()[0] in wanted
    )


def revoke(request):
    root_guard(request)
    if request.get("engineering_login_verified") is not True:
        raise ValueError("verify_new_login_first")
    receipt = json.loads(read_root_file(BACKUP + "/prepared.json").decode("ascii"))
    original_keys = read_root_file(KEYS)
    original_config = read_root_file(CONFIG)
    if (
        digest(original_keys) != receipt["keys_before_sha256"]
        or digest(original_config) != receipt["config_before_sha256"]
    ):
        raise ValueError("inputs_changed")
    candidate = read_root_file(BACKUP + "/sshd_config.candidate")
    if digest(candidate) != receipt["config_candidate_sha256"]:
        raise ValueError("candidate_changed")
    filtered, count = filter_key(original_keys, receipt["key_type"], receipt["key_blob"])
    if digest(filtered) != receipt["keys_after_sha256"] or count != receipt["root_key_occurrences"]:
        raise ValueError("key_filter_changed")
    sessions = checked(["ps", "-C", "sshd", "-o", "args="])["stdout"].splitlines()
    if sum(line.strip().startswith("sshd: root@") for line in sessions) != 1:
        raise ValueError("other_root_ssh_sessions_active")
    before_reload = checked(["/usr/sbin/sshd", "-t", "-f", BACKUP + "/sshd_config.candidate"])
    sudo_policy = checked(["sudo", "-n", "-l", "-U", ENGINEER])
    if "is not allowed to run sudo" not in sudo_policy["stdout"]:
        raise ValueError("engineer_sudo_grant_present")
    try:
        atomic_write(KEYS, filtered, expected=receipt["keys_before_sha256"])
        atomic_write(CONFIG, candidate, expected=receipt["config_before_sha256"])
        checked(["restorecon", CONFIG, KEYS])
        checked(["/usr/sbin/sshd", "-t"])
        checked(["systemctl", "reload", "sshd"])
        root_policy, engineer_policy = effective("root"), effective(ENGINEER)
        if root_policy["permitrootlogin"] != "no" or any(
            engineer_policy[key] != "no"
            for key in (
                "allowtcpforwarding",
                "allowagentforwarding",
                "x11forwarding",
                "passwordauthentication",
                "permittunnel",
                "challengeresponseauthentication",
            )
        ):
            raise ValueError("effective_policy_mismatch")
        result = {
            "stage": "root_ssh_revoked",
            "root_key_removed": count,
            "keys_after_sha256": digest(filtered),
            "config_after_sha256": digest(candidate),
            "root_policy": root_policy,
            "engineer_policy": engineer_policy,
            "sshd_syntax_exit": before_reload["exit"],
            "owner_recovery": "existing_vm_console_root",
            "other_root_ssh_sessions": 0,
            "engineer_sudo_policy": sudo_policy,
            "task4_formal_ready": False,
            "host_isolation_verified": False,
            "private_after": private_metadata(),
        }
        if result["private_after"] != receipt["private_before"]:
            raise ValueError("private_metadata_changed")
        atomic_write(BACKUP + "/revoked.json", json.dumps(result).encode("ascii"))
        return result
    except (OSError, ValueError, RuntimeError):
        atomic_write(CONFIG, original_config)
        atomic_write(KEYS, original_keys)
        checked(["restorecon", CONFIG, KEYS])
        checked(["/usr/sbin/sshd", "-t"])
        checked(["systemctl", "reload", "sshd"])
        raise


def main(request=None):
    if request is None:
        request = json.loads(sys.stdin.read())
    action = sys.argv[1]
    try:
        if action == "filter":
            raw = request["text"].encode("utf-8")
            filtered, count = filter_key(raw, request["key_type"], request["key_blob"])
            result = {"text": filtered.decode("utf-8"), "removed": count}
        elif action == "config":
            result = {"text": hardened_config(request["text"].encode("utf-8")).decode("utf-8")}
        elif action == "prepare":
            result = prepare(request)
        elif action == "revoke":
            result = revoke(request)
        elif action == "probe":
            result = probe()
        else:
            raise ValueError("unknown_action")
        print(json.dumps(result, ensure_ascii=True, sort_keys=True))
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        print(json.dumps({"error_type": type(error).__name__, "stage": action}))
        sys.exit(1)


if __name__ == "__main__":
    main()
