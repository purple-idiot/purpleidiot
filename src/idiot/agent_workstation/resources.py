"""Host and worker resource snapshots for the workstation telemetry stream."""
from datetime import datetime, timezone
import shutil
import threading

try:
    import psutil
except ImportError:  # optional enhancement; base package remains dependency-free
    psutil = None


class ResourceMonitor:
    def __init__(self, workspace_root, *, history_limit=300):
        if isinstance(history_limit, bool) or not isinstance(history_limit, int) or not 1 <= history_limit <= 10000:
            raise ValueError("history_limit must be between 1 and 10000")
        self.workspace_root = str(workspace_root)
        self.history_limit = history_limit
        self._history = []
        self._lock = threading.RLock()
        self._cpu_sampled = False

    def snapshot(self, *, active_processes=()):
        disk = shutil.disk_usage(self.workspace_root)
        timestamp = datetime.now(timezone.utc).isoformat()
        process_rows = []
        if psutil is not None:
            cpu_percent = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory()
            for item in active_processes:
                pid = item.get("pid")
                try:
                    process = psutil.Process(pid)
                    process_rows.append({
                        "pid": pid, "worker_id": item.get("worker_id"),
                        "task_id": item.get("task_id"),
                        "cpu_percent": process.cpu_percent(interval=None),
                        "memory_rss_bytes": process.memory_info().rss,
                        "status": process.status(),
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied, TypeError):
                    process_rows.append({
                        "pid": pid, "worker_id": item.get("worker_id"),
                        "task_id": item.get("task_id"), "status": "unavailable",
                    })
            record = {
                "timestamp": timestamp, "provider": "psutil",
                "host_cpu_percent": cpu_percent,
                "host_memory_total_bytes": memory.total,
                "host_memory_available_bytes": memory.available,
                "host_memory_percent": memory.percent,
                "disk_total_bytes": disk.total, "disk_used_bytes": disk.used,
                "disk_free_bytes": disk.free, "processes": process_rows,
            }
        else:
            record = {
                "timestamp": timestamp, "provider": "stdlib",
                "host_cpu_percent": None, "host_memory_total_bytes": None,
                "host_memory_available_bytes": None, "host_memory_percent": None,
                "disk_total_bytes": disk.total, "disk_used_bytes": disk.used,
                "disk_free_bytes": disk.free,
                "processes": [{
                    "pid": item.get("pid"), "worker_id": item.get("worker_id"),
                    "task_id": item.get("task_id"), "status": "running",
                    "cpu_percent": None, "memory_rss_bytes": None,
                } for item in active_processes],
                "limitations": ["per-process CPU and memory require optional psutil"],
            }
        with self._lock:
            self._history.append(record)
            if len(self._history) > self.history_limit:
                del self._history[:-self.history_limit]
        return record

    def history(self, *, limit=None):
        if limit is None:
            limit = min(100, self.history_limit)
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= self.history_limit:
            raise ValueError("limit must be within the configured history range")
        with self._lock:
            return tuple(self._history[-limit:])


__all__ = ["ResourceMonitor"]
