# Pillow release watch

[Workflow](../.github/workflows/pillow-watch.yml) · [PyPI](https://pypi.org/project/pillow/) · [Upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)

This temporary watch checks for **Pillow 13.1.0** using public package metadata. GitHub runs it at 09:00 America/Montevideo once it is enabled on the default branch. No developer computer, personal credential, package installation or checkout is needed. The job has an empty permissions map and cannot push changes, open issues or approve a release.

## Read a run

Open **Actions → Pillow 13.1.0 availability → Check the exact Pillow release on PyPI**. The run summary shows the observation. A successful job means the query succeeded. Check the summary to distinguish these outcomes.

| Result | Meaning |
| --- | --- |
| WAITING | No file published for the exact version. A release candidate is insufficient. |
| YANKED | All files were withdrawn. Keep the current lock. |
| AVAILABLE | At least one non-withdrawn wheel or source archive has matching metadata. Proceed to compatibility and dependency checks. |
| UNKNOWN | Query or metadata validation failed. The job fails. Retry using Run workflow. |

The check validates metadata without downloading package files. Availability alone does not establish platform support, artifact integrity, or a clean security audit. Resume the lock update separately, refresh the license inventory and review, and require the full CI matrix before continuing Security Intelligence. The workflow creates a run summary and an Actions notice on availability. It does not send messages or change the application.

## Operations and retirement

A pull request touching the workflow or its tests runs a read-only probe. A PR run does not activate the schedule. [GitHub scheduling rules](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule) allow delays and may disable public schedules after 60 days with no repository activity. Once on the default branch, use **Run workflow** for a manual recheck. Select **Disable workflow** when the dependency update has cleared CI, or to roll back the watch.
