# Mainframe Automation Pipeline

A Python-based learning project that automates a common mainframe delivery flow with the Zowe CLI: validate a local JCL member, upload it to a z/OS data set, submit the job, poll its status, and collect spool output.

> Portfolio demonstration reconstructed from the project description. It has not been connected to a live z/OS system or tested against your organization's mainframe. Use a non-production LPAR and review all commands and data set names before running.

## Features
- Python orchestration with clear stages and non-zero failure exit codes.
- Zowe CLI integration through subprocess calls (no credentials stored in source).
- JCL upload to a configured PDS member, job submission, status polling, and spool download.
- JSON configuration and environment-variable overrides.
- Unit tests for configuration and JCL validation.
- GitHub Actions workflow for Python checks.

## Requirements
- Python 3.10+
- Node.js and Zowe CLI installed and available as `zowe`
- A configured and authenticated Zowe CLI profile with permissions for the target data sets and jobs
- Access to a development z/OS system

Install Zowe CLI according to the official Zowe documentation. Configure authentication using your site's approved method. Do not commit passwords, tokens, certificates, or private keys.

## Quick start
1. Copy `config/config.example.json` to `config/config.json`.
2. Update the target JCL data set and member for your environment.
3. Configure the intended Zowe CLI profile as the active/default profile using your site's approved authentication process.
4. Run:

```bash
python -m pipeline --config config/config.json --jcl samples/HELLO.jcl
```

For a dry run that validates inputs and prints the planned steps without invoking Zowe:

```bash
python -m pipeline --config config/config.json --jcl samples/HELLO.jcl --dry-run
```

## Configuration
See `config/config.example.json`. The key `jcl_target` must be a fully qualified PDS or PDSE member, for example `USERID.JCL(HELLO)`. The `spool_dir` is a local output directory.

Environment variables:
- `PIPELINE_TIMEOUT_SECONDS`: optional job polling timeout
- `PIPELINE_POLL_INTERVAL_SECONDS`: optional polling interval

## Pipeline stages
1. Validate the JCL file and configured target.
2. Upload the JCL member with `zowe zos-files upload file-to-data-set`.
3. Submit the data set member with `zowe zos-jobs submit data-set`.
4. Poll `zowe zos-jobs view job-status-by-jobid` until completion or timeout.
5. Download spool files with `zowe zos-jobs download all-spool-by-jobid`.

The exact command options and authorization requirements can vary by Zowe CLI version and site configuration. Run `zowe --help` and the relevant command's `--help` on your installed version if a command differs.

## Tests
Run the standard-library test suite:

```bash
python -m unittest discover -s tests -v
```

## Security and operational notes
- Never put credentials in JSON config, source code, or GitHub repository secrets unless a workflow genuinely needs them.
- This sample expects Zowe CLI authentication to be configured outside the project.
- Review JCL and target data sets before submitting jobs.
- Use a development environment first. The pipeline does not provide approval gates, rollback, production change management, or secret provisioning.
- Job status values and spool availability can differ across z/OS and Zowe CLI versions.
