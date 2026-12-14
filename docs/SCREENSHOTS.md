# PreflightOps screenshots

GitHub renders the repository README and its relative image links in the [Marketplace listing](https://github.com/marketplace/actions/preflightops). The release selector has its own version. Label evaluation images separately from the published Action.

## Current captures

The v0.5.0 release checks reproduced the score, categories and findings below.
The original captures remain in use. Their source revision is recorded here
so a screenshot cannot be mistaken for evidence from a production deployment.

Both images show the local **0.5.0rc1** web app and its built-in **Critical Risk Example**. The source was [f73068a](https://github.com/pedroluna-gh/preflightops/tree/f73068afe70e7b6d728c097cda142a1c5b9a1fa5) with Python 3.12 and Streamlit 1.67.0 from the lockfile. No private pilot or remote integration is needed.

| Image | What to verify |
| --- | --- |
| [Risk results](screenshots/risk-results.png) | The risk score is CRITICAL 100/100. Service controls, change type, Terraform and Kubernetes contribute 125, 20, 125 and 85 points before the cap. Kubernetes shows six findings. |
| [Workspace](screenshots/app-overview.png) | The Risk assessment and Voluntary pilot options appear above the example buttons. The selected example shows synthetic service and Terraform inputs. |

## Refresh the images

1. Use a fresh environment in the reviewed source tree. Run `uv sync --locked --extra app` followed by `uv run --locked --extra app python -m streamlit run app.py --server.address 127.0.0.1 --server.enableCORS true --server.enableXsrfProtection true`.
2. Open a clean browser profile in light mode. The reference viewport is 1060 × 1280 CSS pixels at 1.5× pixel density. Choose **Risk assessment**, select **Critical Risk Example** and collapse **Why this matters**.
3. Capture the workspace from the title through the first row of input editors. Keep the selector visible. Run the assessment and capture **Risk Assessment Results** through the last bar of **Score Breakdown**. Include the explanation of the score cap.
4. Use the running UI without retouching the data. Exclude browser chrome, machine paths, credentials and live systems. Save each PNG below 300 KB with the filenames above. Update the version, example numbers, captions and alternative text together.
5. Open both public pages after deployment. Confirm that both images load and match the reviewed PNGs. Restore the previous README and matching images together if necessary.

## Historical evidence

Keep `preflightops-demo-pr.png` and `github-pr-comment.png` as historical examples of comment delivery. The current [read-only demo](https://github.com/pedroluna-gh/preflightops-demo) shows a summary in the job instead. The archived ServiceNow [workflow](screenshots/servicenow-protected-workflow.png) and [guardrails](screenshots/servicenow-publication-guardrails.png) show a protected test. Do not trigger a live publication to refresh documentation.
