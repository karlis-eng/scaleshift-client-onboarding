# Scaleshift — Client Onboarding

Claude Code skill that automates client onboarding: creates a ClickUp project with phase subtasks from any scope format.

## Structure
```
.claude/skills/create-project/
  SKILL.md               ← Claude Code skill definition
  scripts/
    create-project.py    ← Creates ClickUp project + phases
    lib/
      clickup_utils.py   ← ClickUp API wrapper
```

## Usage
1. Copy `.claude/skills/` into your Claude Code project root
2. Copy `.env.example` → `.env` and fill in your ClickUp keys
3. Run `/create-project` in Claude Code — paste your scope in any format

## What it does
- Takes a client email, project title, and scope (any format — bullets, Notion, Whimsical, rough notes)
- Structures it into 2–6 phases with names and timelines
- Creates the project in ClickUp with phase subtasks linked to the client

## Required env vars
```
CLICKUP_API_KEY=
CLICKUP_PROJECTS_LIST_ID=
```

Full guide → [scaleshift.io/resources](https://scaleshift.io/resources)
