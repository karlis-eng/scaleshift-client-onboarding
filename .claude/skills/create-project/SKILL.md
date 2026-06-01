---
name: create-project
description: Manually create a project in ClickUp with phase subtasks. Use for repeat clients, retainers, or projects scoped in Whimsical/Notion/other tools that have no proposal. Paste any scope format — Claude structures it into phases.
allowed-tools: Bash
---

# Create Project

Use when a project doesn't have a Scaleshift proposal — repeat clients, retainer work, Upwork-native projects, or scopes from Whimsical/Notion/other tools.

For proposal-based projects, the project is **created automatically when the deposit is paid**. Only run this skill if that didn't happen.

## Step 1 — Collect inputs

Ask for:
1. **Client email** — to find the existing Contact in the Clients board
2. **Project title** — descriptive name (e.g. "AI Lead Scoring System", "n8n Workflow Automation")
3. **Platform** — `Direct` or `Upwork`
4. **Scope** — paste anything:
   - Whimsical export (text/markdown)
   - Notion page content
   - Bullet list of deliverables
   - Notes from the scoping call
   - Rough description ("3 n8n workflows connecting X, Y, Z")

## Step 2 — Structure the phases

Read the scope and extract 2–6 phases. For each phase, determine:
- **Name**: Short, action-oriented (e.g. "Setup & Integrations", "Core Workflow Build", "Testing & Handoff")
- **Timeline**: Estimate based on complexity (e.g. "Week 1", "Week 2–3", "Days 1–5")

Present the phase breakdown like this before creating:

```
Project: [Title]
Platform: [Direct / Upwork]
Client: [Name from Clients board]

Phases:
  Phase 1 (Week 1) — [Name]: [what gets built]
  Phase 2 (Week 2) — [Name]: [what gets built]
  Phase 3 (Week 3) — [Name]: [what gets built]

Create this project? (yes / adjust phases first)
```

Wait for confirmation before proceeding.

## Step 3 — Create in Monday.com

Once confirmed, run:

```bash
python "${CLAUDE_SKILL_DIR}/scripts/create-project.py" \
  --email "client@example.com" \
  --title "Project Title" \
  --platform "Direct" \
  --phases '[{"name":"Phase 1 (Week 1) — Setup","desc":""},{"name":"Phase 2 (Week 2) — Core Build","desc":""}]'
```

The script:
1. Finds the Contact in Clients board by email
2. Finds their Account in Accounts board
3. Creates the project item in Client Projects board (linked to Contact + Account)
4. Creates phase subitems

## Step 4 — Report

Report the Monday.com item name and confirm how many phases were created. Remind: "Run `/send-requirements` after the onboarding call to send the client their checklist."

## Required `.env` vars

```
MONDAY_API_KEY=...
MONDAY_PROJECTS_BOARD_ID=5094063199
MONDAY_CLIENTS_BOARD_ID=...
MONDAY_ACCOUNTS_BOARD_ID=...
```
