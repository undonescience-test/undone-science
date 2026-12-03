# Automation: the project's GitHub App

`main` is protected: every change goes through a pull request whose checks
must pass. Three kinds of pull request should not need a maintainer's click:

| Pull request | Opened by | Merged |
|---|---|---|
| A verified solution | its author | automatically, once the trusted verdict says `verified` and the checks pass |
| Problem status changes (`status-updates`) | the status workflow | automatically, once the checks pass |
| An admission (moving `proposals/<id>` to `problems/<id>`) | the admit workflow, once the conditions in GOVERNANCE.md hold | automatically, once the checks pass |

Changes to code, rules and governance stay manual. Human judgement stays where
GOVERNANCE.md puts it: in approvals, objections, rulings on objections, and
challenges.

## Why an App

A pull request created with the workflow's built-in `GITHUB_TOKEN` does not
trigger other workflows, so the checks the ruleset requires would never run on
it. A **GitHub App** acts as a bot account whose pushes and pull requests do
trigger the checks. It can then turn on GitHub's **auto-merge**, which merges
only after the checks pass.

The App never bypasses the protection: it follows the same rules as everyone
else.

## Setting it up (once, as the `undonescience` account)

1. **Create the App.** Go to <https://github.com/settings/apps/new>.
   - **Name**: for example `undone-science-bot`. App names are global; if this
     one is taken, add a suffix.
   - **Homepage URL**: `https://github.com/undonescience/undone-science`.
   - **Webhook**: clear **Active**. No webhook is needed.
   - **Repository permissions**:

     | Permission | Access |
     |---|---|
     | Contents | Read and write |
     | Issues | Read and write |
     | Pull requests | Read and write |
     | Metadata | Read-only (always required) |

     Leave every other permission at *No access*. In particular, the App does
     not get *Workflows*, so it cannot change the workflows themselves.
   - **Where can this GitHub App be installed?** *Only on this account*.
   - Click **Create GitHub App**.
2. **Note the Client ID.** It is shown under *About* on the App's page (it starts with `Iv`).
3. **Generate a private key.** Under **Private keys**, click **Generate a
   private key**. A `.pem` file downloads.
4. **Install the App.** On the App's page, open **Install App**, choose
   `undonescience`, then **Only select repositories** and
   `undone-science`.
5. **Give the repository the credentials.** In
   <https://github.com/undonescience/undone-science/settings/secrets/actions>:
   - in the **Variables** tab, create `BOT_CLIENT_ID` with the Client ID;
   - in the **Secrets** tab, create `BOT_PRIVATE_KEY` with the **entire
     contents** of the `.pem` file.
6. **Delete the downloaded `.pem` file.** The secret is now the only copy. If
   it is ever lost or leaked, generate a new key and delete the old one on the
   App's page.
7. **Repository settings** (a maintainer can also run these with `gh`):
   ```
   gh api -X PATCH repos/undonescience/undone-science -F allow_auto_merge=true -F delete_branch_on_merge=true
   ```

## Checking it works

1. Run **Actions → admit → Run workflow** with **dry_run** ticked. The summary
   lists each candidate and why it can or cannot be admitted yet.
2. Run **Actions → status → Run workflow**. When there is nothing to change,
   it says so and does nothing.

## Dependencies

The workflows install from `tools/requirements.lock`, which pins every package,
including the transitive ones, to a hash (`pip install --require-hashes`).
`tools/requirements.txt` lists only the direct dependencies. To update, change `requirements.txt` and regenerate the lock inside the same
Python version the workflows use, so that the platform-specific dependencies are
the right ones: in a `python:3.12-slim` container run
`pip download -r tools/requirements.txt -d wheels --only-binary=:all:` and write each
wheel's name, version and `sha256` into the lock. Check it with
`pip install --require-hashes --dry-run -r tools/requirements.lock`.

## Switching it off

Delete the `BOT_CLIENT_ID` variable. The admit workflow then skips itself, and
the status and verdict workflows fall back to manual merging. Status changes
are announced in a `[status] pending updates` issue. To revoke access
completely, uninstall or delete the App.
