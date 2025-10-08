#!/usr/bin/python3 -u
import json, subprocess, shlex, sys, time

VM_DF_TIMEOUT = 3
MAX_VMS = 50
UPS_NAME = "cyberpower"
SKIP_PREFIXES = ("sys-",)

def run_text(cmd, timeout=3):
    try:
        p = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=timeout, check=False)
        return p.stdout if p.returncode == 0 else ""
    except Exception:
        return ""

def run_args(args, timeout=3):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
        return p.stdout if p.returncode == 0 else ""
    except Exception:
        return ""

def sensors():
    # Prefer JSON if available
    out = run_text("sensors -j", timeout=2)
    cpu = gpu = None
    if out:
        try:
            import json as _json
            data = _json.loads(out)
            # Heuristics: look for 'Tctl' and 'temp1'
            for chip, vals in data.items():
                for k, v in vals.items():
                    if isinstance(v, dict) and k == "Tctl" and "temp1_input" in v:
                        cpu = v.get("temp1_input", cpu)
                    if isinstance(v, dict) and "temp1_input" in v:
                        gpu = v.get("temp1_input", gpu)
        except Exception:
            out = ""  # fall back to text
    if not out:
        txt = run_text("sensors", timeout=2)
        for line in txt.splitlines():
            if "Tctl" in line and "+" in line:
                try: cpu = float(line.split("+",1)[1].split("°",1)[0])
                except: pass
            if "temp1" in line and "+" in line:
                try: gpu = float(line.split("+",1)[1].split("°",1)[0])
                except: pass
    return {"cpu_temp": cpu, "gpu_temp": gpu}

def ups():
    txt = run_text(f"upsc {UPS_NAME}", timeout=2) or run_text(f"upsc {UPS_NAME}@localhost", timeout=2)
    load = runtime_min = None
    for line in txt.splitlines():
        if line.startswith("ups.load:"):
            try: load = float(line.split(":",1)[1].strip())
            except: pass
        elif line.startswith("battery.runtime:"):
            try: runtime_min = round(float(line.split(":",1)[1].strip())/60.0, 1)
            except: pass
    return {"ups": {"load_pct": load, "runtime_min": runtime_min}}

def qubes():
    # How many VMs are currently running
    running_txt = run_text("qvm-ls --running --raw-list", timeout=3)
    running = len([l for l in running_txt.splitlines() if l.strip()])

    # Figure out which VMs (TemplateVMs + AdminVM/dom0) report updates-available
    toupdate = []

    raw = run_text("qvm-ls --raw-data", timeout=3)
    for line in raw.splitlines():
        if not line.strip():
            continue
        # qvm-ls --raw-data is pipe-separated, VM name is the first field
        vmname = line.split("|", 1)[0]

        # We only care about TemplateVMs and the AdminVM (dom0)
        if ("TemplateVM" in line) or ("AdminVM" in line):
            out = run_args(["qvm-features", vmname, "updates-available"], timeout=3).strip()
            if out in ("1", "true", "True", "yes", "Yes"):
                toupdate.append(vmname)

    return {"qubes": {"running": running, "needs_update": toupdate}}

def _df_pct_used(txt: str):
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[-1] in ("/rw", "/home", "/"):
            raw = parts[-2].rstrip("%")
            try: return float(raw)
            except Exception: return None
    return None

def disks():
    disks_list = []
    running = run_text("qvm-ls --running --raw-list", timeout=3)
    vms = [
        name for name in (l.strip() for l in running.splitlines())
        if name and not name.startswith(SKIP_PREFIXES)
    ][:MAX_VMS]
    for vm in vms:
        out = run_args(["qvm-run", "--pass-io", vm, "df -P /rw"], timeout=VM_DF_TIMEOUT)
        if not out.strip():
            out = run_args(["qvm-run", "--pass-io", vm, "df -P /home"], timeout=VM_DF_TIMEOUT)
        pct = _df_pct_used(out)
        if pct is not None:
            disks_list.append({"vmname": vm, "pct": round(pct, 1)})
    return {"disks": disks_list}

SECTIONS = {
    "sensors": sensors,
    "ups": ups,
    "qubes": qubes,
    "disks": disks,
}

def main():
    # qrexec passes the service argument as argv[1] (and in QREXEC_SERVICE_ARGUMENT).
    # e.g., "sensors", "disks", or "sensors,ups"
    arg = sys.argv[1].strip() if len(sys.argv) > 1 else ""
    want = [a for a in (arg.split(",") if arg else []) if a in SECTIONS] or list(SECTIONS.keys())
    out = {"timestamp": time.time()}
    for name in want:
        try:
            out.update(SECTIONS[name]())
        except Exception:
            # Best-effort: skip failing sections
            pass
    print(json.dumps(out, separators=(",",":")))

if __name__ == "__main__":
    main()

