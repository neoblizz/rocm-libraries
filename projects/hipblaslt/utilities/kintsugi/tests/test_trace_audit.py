# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT

"""``audit_trace`` resolves relative paths per process and fails closed when it cannot."""

from kintsugi.advisor.zeroshot import guard

DENIED = "/data/earlier"


def _audit(lines, initial_cwd=None):
    return guard.audit_trace(lines, guard.LibraryFree(denied_roots=[DENIED]), initial_cwd)


def test_relative_open_after_chdir_into_denied_root_is_a_violation():
    result = _audit(
        [
            'chdir("/data") = 0\n',
            'chdir("earlier") = 0\n',
            'openat(AT_FDCWD, "lib.yaml", O_RDONLY) = 3\n',
        ],
        initial_cwd="/work",
    )
    assert [v["path"] for v in result["violations"]] == ["/data/earlier/lib.yaml"]
    assert result["status"] == "violations"


def test_child_inherits_cwd_from_clone():
    result = _audit(
        [
            '100 chdir("/data/earlier") = 0\n',
            "100 clone(child_stack=NULL, flags=SIGCHLD) = 101\n",
            '100 chdir("/work") = 0\n',
            '101 openat(AT_FDCWD, "x.yaml", O_RDONLY) = 3\n',
        ],
        initial_cwd="/work",
    )
    assert [(v["path"], v["call"]) for v in result["violations"]] == [
        ("/data/earlier/x.yaml", "openat")
    ]


def test_split_clone_lines_and_child_seen_before_parent_resumes():
    result = _audit(
        [
            'chdir("/data/earlier") = 0\n',
            "[pid 200] clone3({flags=CLONE_VM, exit_signal=SIGCHLD}, 88 <unfinished ...>\n",
            '[pid 201] open("a.dat", O_RDONLY) = 4\n',
            "[pid 200] <... clone3 resumed>) = 201\n",
        ],
        initial_cwd="/work",
    )
    assert [v["path"] for v in result["violations"]] == ["/data/earlier/a.dat"]
    assert result["unresolved"] == []


def test_split_chdir_takes_effect_when_it_resumes():
    result = _audit(
        [
            '[pid 7] chdir("/data/earlier" <unfinished ...>\n',
            "[pid 7] <... chdir resumed>) = 0\n",
            '[pid 7] stat("b", {st_mode=S_IFREG}) = 0\n',
        ],
        initial_cwd="/work",
    )
    assert [m["path"] for m in result["metadata"]] == ["/data/earlier", "/data/earlier/b"]


def test_untracked_dirfd_is_unresolved():
    result = _audit(['openat(5, "x", O_RDONLY) = 6\n'], initial_cwd="/work")
    assert result["status"] == "inconclusive"
    assert result["unresolved"][0]["path"] == "x"
    assert "dirfd 5" in result["unresolved"][0]["why"]


def test_tracked_and_annotated_dirfds_resolve():
    result = _audit(
        [
            'openat(AT_FDCWD, "/data/earlier", O_RDONLY|O_DIRECTORY) = 5\n',
            'openat(5, "x", O_RDONLY) = 6\n',
            'openat(9</data/earlier/sub>, "y", O_RDONLY) = 7\n',
        ],
        initial_cwd="/work",
    )
    assert [v["path"] for v in result["violations"]] == [
        "/data/earlier",
        "/data/earlier/x",
        "/data/earlier/sub/y",
    ]
    assert result["unresolved"] == []


def test_fchdir_to_tracked_fd_moves_cwd_and_unknown_fd_loses_it():
    lines = [
        'openat(AT_FDCWD, "/data/earlier", O_RDONLY|O_DIRECTORY) = 5\n',
        "fchdir(5) = 0\n",
        'open("x", O_RDONLY) = 6\n',
        "fchdir(42) = 0\n",
        'open("y", O_RDONLY) = 7\n',
    ]
    result = _audit(lines, initial_cwd="/work")
    assert "/data/earlier/x" in [v["path"] for v in result["violations"]]
    assert [u["path"] for u in result["unresolved"]] == ["y"]


def test_relative_path_without_initial_cwd_is_unresolved():
    result = _audit(['openat(AT_FDCWD, "lib.yaml", O_RDONLY) = 3\n'])
    assert result["status"] == "inconclusive"
    assert result["unresolved"][0]["pid"] is None


def test_unknown_second_root_pid_is_unresolved():
    lines = ['10 open("a", O_RDONLY) = 3\n', '11 open("b", O_RDONLY) = 3\n']
    result = _audit(lines, initial_cwd="/work")
    assert [u["pid"] for u in result["unresolved"]] == [11]


def test_clean_trace_with_initial_cwd():
    result = _audit(
        [
            'openat(AT_FDCWD, "out/kernel.s", O_WRONLY|O_CREAT, 0644) = 3\n',
            'execve("/usr/bin/clang", ["clang"], 0x0 /* 3 vars */) = 0\n',
            "+++ exited with 0 +++\n",
        ],
        initial_cwd="/work",
    )
    assert result["status"] == "clean"
    assert result["violations"] == result["metadata"] == result["unresolved"] == []
    assert result["lines"] == 3


def test_failed_chdir_keeps_cwd():
    result = _audit(
        [
            'chdir("/data/earlier") = -1 ENOENT (No such file or directory)\n',
            'open("x", O_RDONLY) = 3\n',
        ],
        initial_cwd="/work",
    )
    assert result["violations"] == []
    assert result["status"] == "clean"


def test_absolute_paths_checked_without_initial_cwd():
    result = _audit(['open("/data/earlier/z", O_RDONLY) = 3\n'])
    assert result["status"] == "violations"
    assert result["unresolved"] == []
