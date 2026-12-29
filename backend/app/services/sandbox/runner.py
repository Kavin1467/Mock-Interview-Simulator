"""Sandboxed local subprocess code runner with safety checks, timeouts & tree-kill."""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import psutil

MAX_OUTPUT_CHARS = 65536
PYTHON_BANNED_IMPORTS = {"subprocess", "socket", "urllib", "http", "ctypes", "shutil", "pathlib", "multiprocessing", "webbrowser"}
PYTHON_BANNED_CALLS = {"eval", "exec", "compile", "__import__", "open"}

REGEX_GUARDS: dict[str, list[str]] = {
    "javascript": [r"child_process", r"\brequire\s*\(\s*['\"]net['\"]\s*\)", r"\brequire\s*\(\s*['\"]http"],
    "java": [r"ProcessBuilder", r"Runtime\.getRuntime", r"java\.net\."],
    "cpp": [r"\bsystem\s*\(", r"\bfork\s*\(", r"sys/socket\.h"],
}


def _kill_process_tree(pid: int) -> None:
    try:
        parent = psutil.Process(pid)
        for child in parent.children(recursive=True):
            try:
                child.kill()
            except psutil.Error:
                pass
        parent.kill()
    except psutil.Error:
        pass


def estimate_complexity(language: str, code: str) -> str:
    """Quick heuristic time-complexity hint based on loop nesting and sorting calls."""
    lower = code.lower()
    if re.search(r"\.sort\s*\(|sorted\s*\(|arrays\.sort|std::sort", lower):
        return "O(n log n)"

    if language == "python":
        try:
            tree = ast.parse(code)
            max_depth = 0

            def walk(node: ast.AST, depth: int) -> None:
                nonlocal max_depth
                next_depth = depth + 1 if isinstance(node, (ast.For, ast.While)) else depth
                if next_depth > max_depth:
                    max_depth = next_depth
                for child in ast.iter_child_nodes(node):
                    walk(child, next_depth)

            walk(tree, 0)
            if max_depth >= 3:
                return "O(n^3)"
            if max_depth == 2:
                return "O(n^2)"
            if max_depth == 1:
                return "O(n)"
            return "O(1)"
        except SyntaxError:
            return "Unknown"

    # Fallback brace/keyword loop estimate
    loop_count = len(re.findall(r"\b(for|while)\s*\(", lower))
    if loop_count >= 2:
        return "O(n^2)"
    if loop_count == 1:
        return "O(n)"
    return "O(1)"


def _static_safety_check(language: str, code: str) -> str | None:
    if language == "python":
        try:
            tree = ast.parse(code)
        except SyntaxError:
            return None  # Let Python report the exact syntax error nicely
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root in PYTHON_BANNED_IMPORTS:
                        return f"Blocked import '{root}' in local coding sandbox."
            elif isinstance(node, ast.ImportFrom) and node.module:
                root = node.module.split(".")[0]
                if root in PYTHON_BANNED_IMPORTS:
                    return f"Blocked import '{root}' in local coding sandbox."
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in PYTHON_BANNED_CALLS:
                    return f"Blocked call '{node.func.id}()' in local coding sandbox."
        return None

    for pat in REGEX_GUARDS.get(language, []):
        if re.search(pat, code):
            return f"Blocked restricted API matching '{pat}' in local coding sandbox."
    return None


def _run_subprocess(cmd: list[str], *, cwd: Path, stdin_data: str, timeout_sec: float) -> tuple[int, str, str, int, bool]:
    start = time.perf_counter()
    proc = subprocess.Popen(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    timed_out = False
    try:
        stdout, stderr = proc.communicate(input=stdin_data, timeout=timeout_sec)
        returncode = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        _kill_process_tree(proc.pid)
        stdout, stderr = proc.communicate()
        returncode = -1
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    return (
        returncode,
        (stdout or "")[:MAX_OUTPUT_CHARS],
        (stderr or "")[:MAX_OUTPUT_CHARS],
        elapsed_ms,
        timed_out,
    )


def execute_against_tests(
    *,
    language: str,
    source_code: str,
    test_cases: list[dict[str, Any]],
    sandbox_root: Path,
    timeout_sec: float = 3.0,
) -> dict[str, Any]:
    """Compile (if needed) and execute candidate code against test cases in an isolated temp dir."""
    guard_err = _static_safety_check(language, source_code)
    if guard_err:
        return {
            "passed_tests": 0,
            "total_tests": len(test_cases),
            "exec_time_ms": 0,
            "timed_out": False,
            "compile_or_runtime_err": guard_err,
            "test_results": [],
            "estimated_complexity": estimate_complexity(language, source_code),
            "correctness_score": 0.0,
        }

    run_dir = sandbox_root / uuid.uuid4().hex
    run_dir.mkdir(parents=True, exist_ok=True)
    total_ms = 0
    any_timeout = False
    compile_err: str | None = None
    run_cmd: list[str] | None = None

    try:
        if language == "python":
            src = run_dir / "solution.py"
            src.write_text(source_code, encoding="utf-8")
            run_cmd = [sys.executable, "-I", str(src)]

        elif language == "javascript":
            node = shutil.which("node")
            if not node:
                return _unavailable_toolchain("Node.js (node)", len(test_cases), language, source_code)
            src = run_dir / "solution.js"
            src.write_text(source_code, encoding="utf-8")
            run_cmd = [node, str(src)]

        elif language == "java":
            javac = shutil.which("javac")
            java = shutil.which("java")
            if not javac or not java:
                return _unavailable_toolchain("JDK (javac/java)", len(test_cases), language, source_code)
            src = run_dir / "Main.java"
            src.write_text(source_code, encoding="utf-8")
            rc, _out, err, _ms, to = _run_subprocess([javac, str(src)], cwd=run_dir, stdin_data="", timeout_sec=10.0)
            if to or rc != 0:
                return _compile_failure(err or "Java compilation timed out.", len(test_cases), language, source_code)
            run_cmd = [java, "-Xmx128m", "-cp", str(run_dir), "Main"]

        elif language == "cpp":
            gpp = shutil.which("g++")
            if not gpp:
                return _unavailable_toolchain("g++ compiler", len(test_cases), language, source_code)
            src = run_dir / "main.cpp"
            exe = run_dir / ("main.exe" if sys.platform == "win32" else "main")
            src.write_text(source_code, encoding="utf-8")
            rc, _out, err, _ms, to = _run_subprocess(
                [gpp, "-O2", "-std=c++17", str(src), "-o", str(exe)],
                cwd=run_dir,
                stdin_data="",
                timeout_sec=10.0,
            )
            if to or rc != 0:
                return _compile_failure(err or "C++ compilation timed out.", len(test_cases), language, source_code)
            run_cmd = [str(exe)]
        else:
            return _compile_failure(f"Unsupported language '{language}'.", len(test_cases), language, source_code)

        results: list[dict[str, Any]] = []
        passed = 0
        for idx, tc in enumerate(test_cases):
            rc, out, err, elapsed_ms, timed_out = _run_subprocess(
                run_cmd,
                cwd=run_dir,
                stdin_data=tc["input"],
                timeout_sec=timeout_sec,
            )
            total_ms += elapsed_ms
            any_timeout = any_timeout or timed_out
            actual = out.strip()
            expected = tc["expected"].strip()
            ok = (not timed_out) and rc == 0 and actual == expected
            if ok:
                passed += 1
            if not ok and err and compile_err is None:
                compile_err = err.strip()[:1000]
            results.append(
                {
                    "case_index": idx + 1,
                    "hidden": bool(tc.get("hidden")),
                    "passed": ok,
                    "timed_out": timed_out,
                    "exec_time_ms": elapsed_ms,
                    "expected": "(hidden)" if tc.get("hidden") else expected,
                    "actual": "(hidden)" if tc.get("hidden") else (actual or (err.strip()[:200] if err else "")),
                }
            )

        score = round((passed / len(test_cases)) * 100.0, 1) if test_cases else 0.0
        return {
            "passed_tests": passed,
            "total_tests": len(test_cases),
            "exec_time_ms": total_ms,
            "timed_out": any_timeout,
            "compile_or_runtime_err": compile_err,
            "test_results": results,
            "estimated_complexity": estimate_complexity(language, source_code),
            "correctness_score": score,
        }
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)


def _unavailable_toolchain(label: str, total: int, language: str, code: str) -> dict[str, Any]:
    return {
        "passed_tests": 0,
        "total_tests": total,
        "exec_time_ms": 0,
        "timed_out": False,
        "compile_or_runtime_err": f"{label} is not installed or not on PATH on this PC.",
        "test_results": [],
        "estimated_complexity": estimate_complexity(language, code),
        "correctness_score": 0.0,
    }


def _compile_failure(err: str, total: int, language: str, code: str) -> dict[str, Any]:
    return {
        "passed_tests": 0,
        "total_tests": total,
        "exec_time_ms": 0,
        "timed_out": False,
        "compile_or_runtime_err": err.strip()[:1500],
        "test_results": [],
        "estimated_complexity": estimate_complexity(language, code),
        "correctness_score": 0.0,
    }
