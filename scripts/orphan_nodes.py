#!/usr/bin/env python3

from __future__ import annotations

import os
import signal
import subprocess

WINDOWS_PROCESS_TABLE = [
    "powershell",
    "-NoProfile",
    "-Command",
    "Get-CimInstance Win32_Process | "
    'ForEach-Object { "$($_.ProcessId)`t$($_.ParentProcessId)`t$($_.CommandLine)" }',
]


def windows_processes() -> list[tuple[int, int, str]]:
    result = subprocess.run(
        WINDOWS_PROCESS_TABLE, capture_output=True, text=True, errors="replace", check=False
    )
    rows = []
    for line in result.stdout.splitlines():
        pid, _, rest = line.partition("\t")
        ppid, _, cmdline = rest.partition("\t")
        if pid.strip().isdigit() and ppid.strip().isdigit():
            rows.append((int(pid), int(ppid), cmdline))
    return rows


def runs_workspace_node(cmdline: str, workspace: str) -> bool:
    text = cmdline.replace("/", "\\").lower()
    root = workspace.replace("/", "\\").rstrip("\\").lower()
    in_overlay = f"{root}\\install\\lib\\" in text
    in_env = f"{root}\\.pixi\\envs\\" in text and "\\library\\lib\\" in text
    return in_overlay or in_env


def orphaned_node_pids(processes, workspace: str) -> list[int]:
    alive = {pid for pid, _, _ in processes}
    return [
        pid
        for pid, ppid, cmdline in processes
        if ppid not in alive and runs_workspace_node(cmdline, workspace)
    ]


def reap_orphaned_nodes(workspace: str) -> None:
    if os.name != "nt":
        return
    for pid in orphaned_node_pids(windows_processes(), workspace):
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
