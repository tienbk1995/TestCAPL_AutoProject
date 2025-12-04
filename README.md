# Autocapl-framework
This is the development playground for auto MT capl
Welcome to our Autocapl-framework, the official repository for developing a complete, scalable, and modular **CAPL-based automation framework** dedicated to diagnostic testing (DSM), Communication (COM/Flexray...), EDR and ECU behavior verification using Vector CANoe.

This repository provides:
- A solution for automating the Integration Test of the Developers
- A clean architecture for multi-node CAPL automation
- Centralized diagnostic service management
- A reusable DID/test database system
- Templates, utilities, helpers, and reusable function libraries
- Example projects and best-practice guidelines
- And many more....
---

## Project Goals

- Standardize CAPL code structure across the automation team  
- Provide reusable modules for diagnostics (UDS), FlexRay, and CAN communication  
- Support multi-project configurations with DID databases  
- Enable repeatable, automated test execution with rich reporting  
- Keep the codebase scalable, readable, and team-friendly  

---

## Setup & Configuration

### Commit Message Template

To use the standardized commit message template for this project, configure Git with:

```bash
git config commit.template .gitmessage
```

Or globally across all your projects:

```bash
git config --global commit.template /path/to/.gitmessage
```

This template enforces a consistent commit format with:
- **Type**: feat, fix, refactor, test, docs, style, perf, build, config, chore
- **Scope**: test-node, dsm-node, ecu-sim, db, cin, tools, flexray, uds, sysvar, infra, repo
- **Format**: `type(scope): short summary`

Example: `fix(dsm-node): correct NRC parsing for multi-frame diagnostic responses`

---
### **ECU Node (Simulated / Real)**
- The device under test  
- Supports FlexRay and/or CAN communication and other protocols  
- Used for simulation, integration, or SIL testing (future)
