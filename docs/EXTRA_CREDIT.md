# Extra credit: steps and evidence

Extra credit is capped at 15 points, and this project covers all four options (4 × 5 points), so one option can fall short without costing points. Save every piece of evidence in [`docs/evidence/`](evidence/).

| Option | Status | Evidence |
|---|---|---|
| Run metrics (+5) | Built into the pipeline | `output/run_metrics.json`, `docs/evidence/run_metrics.json` |
| GHCR image with a version tag (+5) | Done: `ghcr.io/helenbarrow/penguins-etl:1.0.0` is public, for linux/amd64 and linux/arm64; an anonymous pull and run was checked on 2026-12-01 | `docs/evidence/ghcr-image.txt`, the `docker run ghcr.io/...` command in the README |
| Database load (+5) | Done: 5 documents in `penguins.summary` on MongoDB Atlas; a second run replaced them (still 5), on 2026-12-01 | `docs/evidence/atlas-run.log`, `docs/evidence/atlas-documents.txt` (read back from Atlas) |
| Cloud execution on EC2 (+5) | Done: the GHCR image ran on `t3.micro` instance `i-08626f941a1be61b3` (Amazon Linux 2023, x86_64, us-east-1d) on 2026-12-01. The pipeline and all 31 tests passed, and the instance was then terminated | `docs/evidence/ec2/ec2-run.txt` (run log and saved files), `instance.json`, `console-output.txt` (raw) |

The commands use `helenbarrow` as the GitHub user name, taken from your Lab 09 `Dockerfile`. If yours is different, change it here, in the README, and in the `LABEL` in the `Dockerfile`, always in lowercase.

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

**Evidence:** after a run, `cp output/run_metrics.json docs/evidence/`.

---

## 2. Publish the image on the GitHub Container Registry

**Create the repository first.** On GitHub, create a **public** repository named `penguins-etl` with no README or license (this repository already has both), then push this folder to it. The `source` label in the `Dockerfile` links the image to the repository.

**Log in to ghcr.io** with a personal access token (classic) that has the `write:packages` scope, as in Lab 09, Step 5. `read -s` keeps the token out of your screen and your shell history:

```bash
read -s CR_PAT
```
```bash
echo "$CR_PAT" | docker login ghcr.io -u helenbarrow --password-stdin
```

**Build for both CPU types and push.** Your Mac builds `linux/arm64`, but most graders' computers and EC2 instances are `linux/amd64`. This command builds both, under the version tag `1.0.0`, and pushes them in one step:

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t ghcr.io/helenbarrow/penguins-etl:1.0.0 --push .
```

**Record what the registry holds.** The output should list both platforms:

```bash
docker buildx imagetools inspect ghcr.io/helenbarrow/penguins-etl:1.0.0 | tee docs/evidence/ghcr-image.txt
```

**Visibility: your decision.** New packages are **private**, so only you can pull them. For a grader to run `docker run ghcr.io/helenbarrow/penguins-etl:1.0.0` without a build, the package has to be **public**: on GitHub, open **Packages** → `penguins-etl` → **Package settings** → **Change visibility** → **Public**. A public package **cannot be made private again**, although you can still delete it. Lab 09 told you to keep that lab's image private; for this project, the extra credit asks for a command that works for someone else. The image contains only your code, the public penguins data, and open-source packages. It contains no credentials.

**Check that it works without a build.** Log out so the pull is anonymous, like a grader's, then run the image from an empty folder:

```bash
docker logout ghcr.io
```
```bash
mkdir -p /tmp/ghcr-test/output && cd /tmp/ghcr-test && docker run --rm --pull always -v "$(pwd)/output:/app/output" ghcr.io/helenbarrow/penguins-etl:1.0.0
```

---

## 3. Load into MongoDB Atlas

Use the Atlas cluster from Classes 05 and 07. In Atlas, check that **Network Access** allows your current IP address, and the EC2 instance's address if you also run it there.

```bash
cp .env.example .env
```

Edit `.env` and put in your values. Put quotes around a value that contains special characters. Then load the variables into your shell and run the container, passing the variables **by name**:

```bash
set -a; source .env; set +a
```
```bash
docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" -e MONGODB_ATLAS_URL -e MONGODB_ATLAS_USER -e MONGODB_ATLAS_PWD penguins-etl:1.0.0 2>&1 | tee docs/evidence/atlas-run.log
```

The log should end with `Saved 5 documents to MongoDB Atlas`, and `output/run_metrics.json` should show `"mongodb_documents_written": 5`. In Atlas, open **Data Explorer** → `penguins` → `summary`, take a screenshot showing the 5 documents, and save it as `docs/evidence/atlas-summary.png`.

If the run fails with `ServerSelectionTimeoutError`, Atlas could not be reached. Most often, the IP access list doesn't include your address. If it fails with `Authentication failed`, check the user name and password.

**Never commit `.env`.** Git and Docker both ignore it, but check `git status` before every commit anyway.

---

## 4. Run on an AWS EC2 instance

**How the evidence in `docs/evidence/ec2/` was made.** The instance was launched with the AWS CLI. Its user data, [`docs/ec2-user-data.sh`](ec2-user-data.sh), installs Docker at first boot, runs the public image `ghcr.io/helenbarrow/penguins-etl:1.0.0` with a host folder mounted at `/app/output`, runs the tests, and prints the instance metadata and the saved files to the serial console. No SSH key and no open inbound port were needed:

```bash
aws ec2 run-instances --image-id <AL2023 x86_64 AMI> --instance-type t3.micro --count 1 --user-data file://docs/ec2-user-data.sh --metadata-options HttpTokens=required --tag-specifications 'ResourceType=instance,Tags=[{Key=Name,Value=penguins-etl-run}]'
```
```bash
aws ec2 get-console-output --instance-id <INSTANCE-ID> --latest --output text --query Output > docs/evidence/ec2/console-output.txt
```

The instance was terminated after the console output was saved.

**Manual alternative with SSH**, following Class 09, Part 3 (Docker on an EC2 instance). In the Learner Lab:

1. Launch an instance: **Amazon Linux 2023**, type `t3.micro`, your key pair (`vockey` / `labsuser.pem`), and a security group that allows SSH from **My IP**.
2. Connect with SSH. Replace `<PUBLIC-IP>`:

   ```bash
   ssh -i ~/Downloads/labsuser.pem ec2-user@<PUBLIC-IP>
   ```

3. Install Docker and git, and let `ec2-user` run Docker. Then log out and back in, so the group change takes effect:

   ```bash
   sudo dnf install -y docker git && sudo systemctl enable --now docker && sudo usermod -aG docker ec2-user
   ```

4. Clone the repository, build, and run it with the log saved. Building on the instance also proves that the `Dockerfile` works on `linux/amd64`. Alternatively, run the GHCR image without a build.

   ```bash
   git clone https://github.com/helenbarrow/penguins-etl.git && cd penguins-etl
   ```
   ```bash
   docker build -t penguins-etl:1.0.0 . && docker run --rm -v "$(pwd)/data:/app/data:ro" -v "$(pwd)/output:/app/output" penguins-etl:1.0.0 2>&1 | tee output/ec2-run.log
   ```

   The container's user `app` has uid 1000, the same as `ec2-user`, so it can write to the mounted `output/` folder.

5. Record which machine it ran on:

   ```bash
   { date -u; ec2-metadata --instance-id --instance-type --availability-zone; uname -m; docker --version; } | tee output/ec2-instance.txt
   ```

6. On **your computer**, copy the results back into the evidence folder:

   ```bash
   mkdir -p docs/evidence/ec2 && scp -i ~/Downloads/labsuser.pem "ec2-user@<PUBLIC-IP>:penguins-etl/output/*" docs/evidence/ec2/
   ```

7. Take a screenshot of the terminal showing the run on the instance and save it as `docs/evidence/ec2/ec2-run.png`. Then **terminate the instance**.
