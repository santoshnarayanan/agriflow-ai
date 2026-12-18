# Security policy

## Supported versions

AGRIFLOW-AI is a learning and research project. Only the latest code on `main` is supported. Older branches and phase branches are not maintained.

## Reporting a vulnerability

Please do not open a public issue for a security problem.

- If GitHub's private vulnerability reporting is enabled for this repository, use the **Security** tab and choose **Report a vulnerability**.
- Otherwise, contact the maintainer privately through their GitHub profile, and describe the problem without posting exploit details in public.

Please include:

- what you found, and where (file and route, if you know them)
- the steps to reproduce it
- the effect you expect an attacker could have

## What to expect

This is a personal project, so responses may take some time. The maintainer will confirm receipt, check the report, and fix it on `main` where practical.

## Things to keep out of reports and commits

- API keys, including the Anthropic and Voyage keys in `.env`. If a key is exposed, revoke it in the provider's console straight away, then create a new one.
- Real farm, field or personal data. The project's data is simulated, and it should stay that way in shared issues.
