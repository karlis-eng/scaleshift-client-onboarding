"""
/create-project helper — creates a project task in ClickUp with phase subtasks.
For non-proposal projects (retainers, Upwork-native, Whimsical scopes).
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent.parent.parent
env_file = ROOT / ".env"
if env_file.exists():
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, _, v = line.partition("=")
            os.environ.setdefault(k.strip(), v.strip())

sys.path.insert(0, str(ROOT / ".claude" / "skills" / "lead-pipeline" / "scripts" / "lib"))
import clickup_utils as clickup


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--email",    required=True)
    parser.add_argument("--title",    required=True)
    parser.add_argument("--type",     default="One-time", choices=["One-time", "Retainer"])
    parser.add_argument("--value",    default="", help="Project value e.g. 4000")
    parser.add_argument("--phases",   default="[]", help="JSON array of {name, desc} objects")
    args = parser.parse_args()

    projects_list = os.environ.get("CLICKUP_PROJECTS_LIST_ID")
    if not projects_list:
        print("Error: CLICKUP_PROJECTS_LIST_ID not set", file=sys.stderr)
        sys.exit(1)

    print(f"Creating project '{args.title}' for {args.email}...")

    custom_fields = {
        "Client Email": args.email.strip().lower(),
        "Type":         args.type,
    }
    if args.value:
        try:
            custom_fields["Value"] = float(args.value.replace(",", "").replace("€", "").strip())
        except ValueError:
            print(f"Warning: could not parse value '{args.value}' — skipping")

    project_id = clickup.create_task(projects_list, args.title, "Active", custom_fields)
    print(f"Project created: '{args.title}' (ID: {project_id})")

    phases = json.loads(args.phases)
    phases_created = 0
    for phase in phases:
        name = phase.get("name", "").strip()
        if not name:
            continue
        try:
            clickup.create_subtask(project_id, projects_list, name)
            phases_created += 1
            print(f"  Phase: {name}")
        except Exception as e:
            print(f"  Warning: could not create phase '{name}': {e}")

    print(f"\n{phases_created} phase(s) created.")
    print(f"Project is live in ClickUp. Run /send-requirements after the onboarding call.")
    print(json.dumps({"ok": True, "project_id": project_id, "phases": phases_created}))


if __name__ == "__main__":
    main()
