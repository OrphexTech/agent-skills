# Install a skill

The repository follows the skills directory convention: every skill is a directory containing SKILL.md. Install one selected directory with the pinned skills CLI version 1.7.0.

Run these commands in your terminal with Node.js and npm available. The agent label "Claude" refers to the terminal agent targeted by `--agent claude-code`; the installer places files in its project or user skill directory. These commands do not upload skills to a Claude web chat.

## Choose an agent and scope

Copy the command from the [skill directory](https://mcp.orphex.co/skills) or pin the latest commit yourself. Run from the project directory.

~~~sh
repo=https://github.com/OrphexTech/agent-skills
revision=$(git ls-remote "$repo" refs/heads/main | cut -f1)
test -n "$revision" && npx skills@1.7.0 add "$repo/tree/$revision/skills/orphex-weekly-performance-review" --agent codex
~~~

Choose `--agent claude-code` for Claude Code or add `--global` for user scope. Use the same revision to compare the full folder, including linked resources, with the installed files.

Expected agent skill directories are:

| Agent | Project scope | User scope |
| --- | --- | --- |
| Codex | .agents/skills/<slug>/SKILL.md | ~/.agents/skills/<slug>/SKILL.md |
| Claude | .claude/skills/<slug>/SKILL.md | ~/.claude/skills/<slug>/SKILL.md |

Skills CLI 1.7.0 treats Codex as a universal agent and uses its shared `.agents/skills` directory for both project and user scope. This is the pinned installer's target; it does not use `$CODEX_HOME/skills` for these commands. The installer can use shared source directories and links internally. The selected agent's discovery path and the final target displayed by the installer are the source of truth for a particular installation.

## Verify an installation

The v1.7.0 CLI can list installed skills in JSON, but its command set has no dedicated verify or check command. Use list to confirm registration, then compare every installed resource with the checked-out revision to verify its bytes. For project-scoped Codex:

~~~sh
npx skills@1.7.0 list --agent codex --json
diff -rq -- skills/orphex-weekly-performance-review .agents/skills/orphex-weekly-performance-review
~~~

For Claude, compare the complete folder with .claude/skills/<slug>. For a user-scope install, use the corresponding global path from the table above. The CLI list command can filter by agent and global scope:

~~~text
npx skills@1.7.0 list --agent claude-code --json
npx skills@1.7.0 list --global --agent codex --json
npx skills@1.7.0 list --global --agent claude-code --json
~~~

See the pinned [Skills CLI v1.7.0 command help](https://github.com/vercel-labs/skills/blob/v1.7.0/src/cli.ts) for its supported list, add, and remove options.

## Update one skill

Save any local edits first. Resolve the new source commit and run the chosen command in the same scope. Check every resource against that revision. Installing an older tag restores its original contents.

## Remove an installation

Remove only the selected skill, agent, and scope:

~~~sh
npx skills@1.7.0 remove orphex-weekly-performance-review --agent codex
npx skills@1.7.0 remove --global orphex-weekly-performance-review --agent codex
~~~

Use claude-code to target Claude. The CLI prompts before removal unless --yes is supplied.

The Skills CLI can preserve a canonical skill directory when another detected universal agent shares that location. For Codex, the canonical directory is `.agents/skills/<slug>` in a project and `~/.agents/skills/<slug>` for user scope. The file may therefore remain after `remove --agent codex` even when that command exits successfully. If you intend to remove the skill for every universal agent sharing that location, first compare the complete retained folder to the reviewed source, then remove only that skill directory. For example, from a checkout of the reviewed release:

~~~sh
source_root="/absolute/path/to/reviewed/agent-skills"
project_root="/absolute/path/to/target/project"
skill="orphex-weekly-performance-review"
diff -rq -- "$source_root/skills/$skill" "$project_root/.agents/skills/$skill" && rm -r -- "$project_root/.agents/skills/$skill"
diff -rq -- "$source_root/skills/$skill" ~/.agents/skills/$skill && rm -r -- ~/.agents/skills/$skill
~~~

Each command verifies the installed bytes before deletion and targets only that slug. Deleting a shared Codex canonical copy removes it for all universal agents using the same shared directory. Leave it in place if another agent should continue using the skill. The CLI's preservation behavior is documented in its pinned [v1.7.0 removal source](https://github.com/vercel-labs/skills/blob/v1.7.0/src/remove.ts).

For manual installation, copy the selected skill directory intact into the agent's skills directory. The directory must retain its SKILL.md filename. The skill body may refer to supporting files through relative links; copy all those resources with it.

These instructions describe distribution. See the versioned [evaluation report](../evaluations/README.md) for actual tested runtime coverage and limitations; confirm behavior and data definitions in the target operating environment.


Standalone skills install their linked CSV templates, fictional examples, input/business-context references and optional offline calculator with SKILL.md. Verify every installed file against the pinned source revision; checking only SKILL.md does not establish resource integrity. The repository smoke performs that full-file comparison. No evaluation fixtures or run records are installed.
