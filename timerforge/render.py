"""Render systemd service and timer units for a validated job spec."""

from __future__ import annotations

from pathlib import Path

from timerforge.spec import JobSpec

SERVICE_SUFFIX = ".service"
TIMER_SUFFIX = ".timer"


def _quote_env(value: str) -> str:
    if not value:
        return '""'
    if any(char in value for char in ' \t"\\'):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return value


def render_service(job: JobSpec) -> str:
    """Return the text of the ``.service`` unit for ``job``."""
    lines = ["[Unit]"]
    lines.append(f"Description={job.description or 'Scheduled job ' + job.name}")
    lines.append("")
    lines.append("[Service]")
    lines.append("Type=oneshot")
    lines.append(f"ExecStart={job.command}")
    if job.user:
        lines.append(f"User={job.user}")
    if job.working_directory:
        lines.append(f"WorkingDirectory={job.working_directory}")
    for key in sorted(job.environment):
        lines.append(f"Environment={key}={_quote_env(job.environment[key])}")
    lines.append(f"TimeoutStartSec={job.timeout}")
    lines.append("")
    return "\n".join(lines)


def render_timer(job: JobSpec) -> str:
    """Return the text of the ``.timer`` unit that triggers ``job``."""
    lines = ["[Unit]"]
    lines.append(f"Description=Timer for {job.name}")
    lines.append("")
    lines.append("[Timer]")
    lines.append(f"OnCalendar={job.schedule}")
    lines.append(f"Unit={job.unit_stem}{SERVICE_SUFFIX}")
    if job.persistent:
        lines.append("Persistent=true")
    lines.append("")
    lines.append("[Install]")
    lines.append("WantedBy=timers.target")
    lines.append("")
    return "\n".join(lines)


def unit_paths(job: JobSpec, outdir: str | Path) -> tuple[Path, Path]:
    """Return the service and timer paths without touching the filesystem."""
    directory = Path(outdir)
    return (
        directory / (job.unit_stem + SERVICE_SUFFIX),
        directory / (job.unit_stem + TIMER_SUFFIX),
    )


def write_units(job: JobSpec, outdir: str | Path) -> list[Path]:
    """Write both unit files into ``outdir`` and return their paths."""
    directory = Path(outdir)
    directory.mkdir(parents=True, exist_ok=True)
    service_path, timer_path = unit_paths(job, directory)
    service_path.write_text(render_service(job), encoding="utf-8")
    timer_path.write_text(render_timer(job), encoding="utf-8")
    return [service_path, timer_path]
