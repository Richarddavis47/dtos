# Resume the DTOS Phase 2 guarded release

The exact application identity is in source.json. Work on the existing feature branch and PR. The baseline is v1.22.129/build 2344, commit 5e0f7c190794ac43e402c3be7773653fd83a5b50. Planned release is v1.22.130/build 2345.

Inspect the existing Docker container from canonical-invocation.json and existing exact GitHub checks before launching anything. Recover an interrupted controller with recover-local-controller.py and follow validation-progress-original.jsonl. The host controller only monitors the current PR head and downloads originals. It never dispatches duplicate checks. Keep failed attempts and exact successful evidence separate.

After canonical and focused receipts pass, the queue runs native preservation and produces the standing visual diff. Inspect changed pixels, verify the reviewed hashes and run finish-visual-records.py and assemble-customer-acceptance.py. Then seal the evidence packet. The guarded publication branch is isolated from the application tree. Verify the finalized plan and run publisher controls before dispatch. The preparation receipt is required for merge. The publication controller verifies the exact deployed tree and immutable attachments after deployment.

The phase2-audit.md report records the historical and external-comparison limits, matched arithmetic, and where existing logic was reused. The original matched UI, external and controlled replay outputs are separate directories. No owner state was altered.
