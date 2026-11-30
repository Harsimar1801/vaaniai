# Working on Vaani AI

Read [the full brief](docs/MASTER_SPEC.md), [status](docs/DEVELOPMENT_STATUS.md), and the relevant documents below before every phase. Inspect the repository, dependencies and existing implementations first. Implement only the authorized phase. Preserve working behavior and public contracts across phases. A change to one requirement leaves the others in force.

- Use the [architecture](docs/ARCHITECTURE.md) and [API contracts](docs/API_CONTRACTS.md) when designing changes. Record consequential decisions in [decisions](docs/DECISIONS.md).
- Route external services through replaceable providers. Verify official access, terms, cost, retention and quotas in the [provider matrix](docs/PROVIDER_MATRIX.md). Keep secrets server-side and out of version control. Obtain explicit approval before introducing a paid service.
- Follow the [privacy design](docs/PRIVACY.md). Create a fresh guest session for every call, delete on end, expire on abandonment and keep recordings and transcripts out of persistent storage.
- Require provenance for live information and explicit confirmation for transfers. Label dialler, controlled WebRTC and PSTN operations accurately. Never substitute invented results or present a fixture as live.
- Deliver CPU-compatible Docker Compose. Keep local LLMs, GPU runtimes, paid telephony and business or caller registration optional. Claim language support only for tested flows.
- Follow [testing](docs/TESTING.md). Run deterministic tests, prior regressions and Compose health checks each phase. Mock provider dependencies by default and enable live tests separately. Supply exact manual steps and expected outcomes.
- Update status with actual commands, results, failures and skipped checks. Revise architecture, contracts and [known issues](docs/KNOWN_ISSUES.md) as applicable. Stop at phase completion and wait for the next instruction.
