# Extra credit: what was done and the evidence

This project covers all four extra-credit options. All evidence is in [`docs/evidence/`](evidence/).

| Option | Status | Evidence |
|---|---|---|
| Run metrics (+5) | Built into the pipeline | `output/run_metrics.json` after any run; a saved copy in [`docs/evidence/run_metrics.json`](evidence/run_metrics.json) |
| GHCR image with a version tag (+5) | `ghcr.io/helenbarrow/penguins-etl:1.0.0` is public, for linux/amd64 and linux/arm64. An anonymous (logged-out) pull and run was checked on 2026-12-01 | [`docs/evidence/ghcr-image.txt`](evidence/ghcr-image.txt), and the `docker run ghcr.io/...` command in the README |
| Database load (+5) | 5 documents in `penguins.summary` on MongoDB Atlas. A second run replaced them (still 5 documents), on 2026-12-01 | [`atlas-summary.png`](evidence/atlas-summary.png) (Atlas Data Explorer screenshot), [`atlas-run.log`](evidence/atlas-run.log), [`atlas-documents.txt`](evidence/atlas-documents.txt) (the documents read back from Atlas) |
| Cloud execution on EC2 (+5) | The GHCR image ran on `t3.micro` instance `i-08626f941a1be61b3` (Amazon Linux 2023, x86_64, us-east-1d) on 2026-12-01. The pipeline and all 31 tests passed; the instance was then terminated | [`ec2/ec2-run.txt`](evidence/ec2/ec2-run.txt) (run log and the saved output files), [`ec2/instance.json`](evidence/ec2/instance.json), [`ec2/console-output.txt`](evidence/ec2/console-output.txt) (raw console) |

---

## 1. Run metrics

Every run logs one summary line and writes `output/run_metrics.json`:

```json
{
  "input_file": "data/penguins.csv",
  "started_at": "2026-12-01T19:25:51+00:00",
  "records_read": 344,
  "records_rejected": 2,
  "rejected_by_reason": { "missing body_mass_g": 2 },
  "duplicates_removed": 0,
  "records_written": 342,
  "summary_rows": 5,
  "mongodb_documents_written": null,
  "elapsed_seconds": 0.012
}
```

`rejected_by_reason` breaks the rejections down by rule, and `mongodb_documents_written` is `null` when Atlas is not configured.

---

## 2. Image on the GitHub Container Registry

The image was built for both CPU types (Apple Silicon Macs are `linux/arm64`; most other computers and EC2 instances are `linux/amd64`) and pushed under the version tag `1.0.0`, after logging in to ghcr.io with a personal access token that has the `write:packages` scope (Lab 09, Step 5):

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t ghcr.io/helenbarrow/penguins-etl:1.0.0 --push .
```

The registry's record of the image, with both platforms, was saved with:

```bash
docker buildx imagetools inspect ghcr.io/helenbarrow/penguins-etl:1.0.0 > docs/evidence/ghcr-image.txt
```

The package is **public**, so it can be pulled without a GitHub account. It contains only the code, the public penguins data, and open-source packages; no credentials.

**Run it without a build** (after `docker logout ghcr.io`, the pull is anonymous, as it would be for a grader):

```bash
mkdir -p output && docker run --rm --pull always -v "$(pwd)/output:/app/output" ghcr.io/helenbarrow/penguins-etl:1.0.0
```

---

## 3. Load into MongoDB Atlas

The credentials are read from environment variables, never from the code or the image. [`.env.example`](../.env.example) lists them; the real `.env` is ignored by both git and Docker. The variables are passed to the container **by name**, so the password does not appear in the command:

```bash
cp .env.example .env
```
```bash
set -a; source .env; set +a
```
```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" -e MONGODB_ATLAS_URL -e MONGODB_ATLAS_USER -e MONGODB_ATLAS_PWD penguins-etl:1.0.0
```

The log of that run ([`atlas-run.log`](evidence/atlas-run.log)) ends with `Saved 5 documents to MongoDB Atlas`. Each document's `_id` is `"<species>/<island>"`, so running the pipeline again replaces the 5 documents instead of adding copies. [`atlas-documents.txt`](evidence/atlas-documents.txt) shows the documents read back from the collection afterwards.

The Atlas Data Explorer shows the same 5 documents in `Cluster0` → `penguins` → `summary`:

![MongoDB Atlas Data Explorer showing the 5 summary documents in penguins.summary](evidence/atlas-summary.png)

Troubleshooting: `ServerSelectionTimeoutError` means Atlas could not be reached (usually the Atlas **Network Access** list does not include the computer's IP address); `Authentication failed` means the user name or password is wrong.

---

## 4. Run on an AWS EC2 instance

The instance was launched with the AWS CLI. Its user data, [`docs/ec2-user-data.sh`](ec2-user-data.sh), installs Docker at first boot, runs the public image `ghcr.io/helenbarrow/penguins-etl:1.0.0` with a host folder mounted at `/app/output`, runs the tests, and prints the instance metadata and the saved files to the serial console. No SSH key or open inbound port was needed:

```bash
aws ec2 run-instances --image-id <AL2023 x86_64 AMI> --instance-type t3.micro --count 1 --user-data file://docs/ec2-user-data.sh --metadata-options HttpTokens=required --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=penguins-etl-run}]'
```
```bash
aws ec2 get-console-output --instance-id <INSTANCE-ID> --latest --output text --query Output > docs/evidence/ec2/console-output.txt
```

[`ec2-run.txt`](evidence/ec2/ec2-run.txt) is the relevant part of that console output. It shows:

- the instance ID, type, availability zone, AMI, and CPU architecture (x86_64);
- the image pulled from GHCR and the pipeline log, ending with `pipeline exit code: 0`;
- the files saved in the host folder `/home/ec2-user/penguins-etl/output` after the container exited, and their contents;
- the test run inside the container: `31 passed`, `tests exit code: 0`.

The instance was terminated after the console output was saved.

The same run can be done by hand over SSH, as in Class 09 (Docker on an EC2 instance): install Docker with `sudo dnf install -y docker git`, clone this repository, and use the build and run commands from the README. The container's user `app` has uid 1000, the same as `ec2-user`, so it can write to the mounted `output/` folder.
