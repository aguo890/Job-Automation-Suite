# Compensation reconciliation report

Generated: 2026-12-05 23:08 UTC  
Job data: `job-scraping-app/data/jobs_agg.json` (feed generated_at 2026-12-05T16:38:17.516530)
Band table: `job-scraping-app/config/comp_bands.yaml` — 40 companies, v1, updated 2026-12-05

**levels.fyi status:** blocked (AWS WAF Human Verification). `/js/salaryData.json` → 403, `/api/salaries` → 404, company pages and `/t/*` → 202/405 challenges. The curated table is the fallback of record. Run `--levels-fyi` for a fresh probe.

## 1. Coverage

- Jobs in feed: **8,089** across **215** companies
- Posted range (`min < max`): **5,044** (62.4%)
- No comp in feed: **2,789** (34.5%)
- Single point (`min == max`): **256** (3.2%)
- `salary_display` is the band midpoint: **5,044** of 5,044 ranged jobs (the Oklo lesson: display is lossy, use min/max)
- Jobs at table-backed companies: **2,215** (27.4%)
- Missing comp at table-backed companies: **507** jobs across **29** companies — reconcilable today
- Jobs needing reconciliation at table-backed companies (missing or single-point): **619** (507 missing + 112 single-point)

## 2. Company band reference

| Company | Band | Locations | Equity | Source | Last verified |
|---|---|---|---|---|---|
| Lambda Labs | $255K–$340K — Software Engineer, Data Center Tooling<br>$230K–$306K — same req, Bellevue location band | San Francisco, San Jose, SF, Bay Area<br>Bellevue | equity per posting (amount not stated) | live posting page | 2026-11-24 |
| Etched | $175K–$350K — Supercomputing Engineer, Fleet Software; on-site | San Jose | significant equity | live posting page | 2026-11-26 |
| Thinking Machines Lab | $300K–$350K — SWE, Evaluation Platform / Infra; on-site SF/NY | San Francisco, New York | not stated | jobs_agg posted band | 2026-12-05 |
| Cohere | $200K–$325K — SWE, GPU Infrastructure — CA/NY/WA band<br>$175K–$290K — SWE, GPU Infrastructure — all-other-US band<br>$140K–$325K — FDE, Agentic Platform — CA/NY/WA band<br>$120K–$275K — FDE, Agentic Platform — all-other-US band<br>CA$250K–CA$400K — SWE, GPU Infrastructure — Canada band | California, CA, New York, NY, Washington, WA, Seattle<br>Memphis, Tennessee, TN, United States<br>California, CA, New York, NY, Washington, WA, Seattle<br>Memphis, Tennessee, TN, United States<br>Canada, Toronto, Montreal, Vancouver, Ottawa | equity offered | live posting page | 2026-11-28 |
| Baseten | $200K–$400K — SWE, Inference Product (office not recorded in log) | any / not stated | equity | live posting page | 2026-11-26 |
| Fireworks AI | $200K–$290K — AI Product Engineer, Nexus; hybrid MWF | San Mateo | equity | live posting page | 2026-11-26 |
| Cerebras | $136K–$280K — observed envelope, not a company-wide band | any / not stated | not captured | jobs_agg posted band (observed envelope) | 2026-12-05 |
| Zoox | $196K–$242K — Automation Engineer, Compute Software Performance | Foster City | not stated | live posting page | 2026-11-27 |
| Oklo | $115K–$190K — Instrumentation and Controls Engineer | Santa Clara, Remote | not stated | live posting page | 2026-11-27 |
| Relativity Space | $130K–$196K — SWE II / Systems Integration Engineer II; 2+ yrs | Long Beach | not stated | live posting page | 2026-11-28 |
| Redwood Materials | $152.5K–$342.5K — Power Electronics Controls / Software Validation Engineer, Energy Storage | San Francisco | not captured | jobs_agg posted band | 2026-12-05 |
| Astera Labs | $148.5K–$255K — System Validation Engineer, All Levels; ~$201K midpoint | San Jose | not stated | live posting page | 2026-11-28 |
| Modal | $200K–$300K — Infrastructure Security Engineer | New York | not stated | jobs_agg posted band | 2026-12-05 |
| Sierra | $230K–$390K — Software Engineer, Security (office not recorded in log) | any / not stated | not stated | jobs_agg posted band | 2026-12-05 |
| Notion | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | San Francisco, New York | not stated | jobs_agg posted band | 2026-12-05 |
| Vercel | $156.8K–$235.2K — SWE, CDN Content; 100% telecommuting permitted, hybrid SF | Remote, San Francisco | not stated | live posting page | 2026-11-27 |
| Fluidstack | $224K–$300K — Product Engineer, Data Center Automation; NY on-site | New York | not stated | live posting page | 2026-11-24 |
| Ramp | $168K–$324.5K — SWE, Production Engineering | any / not stated | equity | live posting page | 2026-11-26 |
| Cloudflare | $136K–$187K — DCSC Automation Specialist — CO band<br>$150K–$206K — DCSC Automation Specialist — WA-DC band | Colorado, CO<br>Washington, WA, Washington, DC | not stated | live posting page | 2026-11-28 |
| Skild AI | $100K–$300K — Robotics Application Engineer; very wide posted band | Pittsburgh, San Mateo | not stated | live posting page | 2026-11-27 |
| Pure Storage | $208.8K–$255.2K — Server Test Engineer | Santa Clara | not stated | live posting page | 2026-11-28 |
| Neuralink | $128K–$281K — SWE, BCI Applications; junior-to-senior | Austin, Fremont, South San Francisco | RSUs | live posting page | 2026-11-26 |
| Anthropic | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | San Francisco, New York, Seattle | equity not captured | jobs_agg posted band | 2026-12-05 |
| SambaNova | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | Austin, San Jose | not stated | jobs_agg posted band | 2026-12-05 |
| Nscale | $130K–$200K — Site Reliability Engineer; HPC/GPU Systems 100K-140K, early-career 80K-130K | Houston, New York, San Francisco, Seattle | not captured | jobs_agg posted band | 2026-12-05 |
| Figure AI | $130K–$250K — Software Integration Engineer | any / not stated | not stated | live posting page | 2026-11-26 |
| ClickHouse | $230K–$260K — Full Stack SWE, Postgres — US premium band<br>$190K–$220K — Full Stack SWE, Postgres — non-premium band | US Premium<br>elsewhere | equity | live posting page | 2026-11-26 |
| OpenAI | $177K–$285K — Controls Engineer, BMS & EPMS | San Francisco | equity | live posting page | 2026-11-26 |
| Retell AI | $180K–$300K — Applied AI Engineer (Customer Facing) | San Francisco | equity | live posting page | 2026-11-27 |
| Vast.ai | $165K–$260K — SWE, Security; on-site Westwood LA | Los Angeles, Westwood | equity + bonus | live posting page | 2026-11-28 |
| Sunday Robotics | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | Redwood City | equity | live posting page | 2026-11-28 |
| Reflex Robotics | $215K–$300K — Controls Engineer | New York, San Francisco | not stated | live posting page | 2026-11-28 |
| Astranis | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | San Francisco<br>San Francisco | ISOs | live posting page | 2026-12-03 |
| Snowflake | $160K–$230K — SWE, Identity & Access Management; Bellevue hybrid | Bellevue | not stated | live posting page | 2026-11-27 |
| Edviro | $160K–$260K — Member of Technical Staff; new grads ok | San Francisco, Remote | 0.50%-2.00% equity | live posting page | 2026-11-28 |
| Greptile | $170K–$300K — Engineer, Product Engineering; new grads ok | any / not stated | not stated | live posting page | 2026-11-28 |
| Fieldguide | $160K–$310K — SWE, AgentOps; 1+ years | any / not stated | not stated | live posting page | 2026-11-28 |
| Rudus | $140K–$160K — Founding Engineer; new grads ok | any / not stated | equity | live posting page | 2026-11-28 |
| Torus | $150K–$250K — AI Engineer (physical infrastructure); 1+ years | any / not stated | not stated | live posting page | 2026-11-28 |
| AgentPhone | $140K–$250K — Founding Engineer; new grads ok | any / not stated | not stated | live posting page | 2026-11-28 |

_Five flat figures logged during 2026-11 applications (Thinking Machines, Modal, Sierra, Notion, SambaNova) were `salary_display` midpoints, not bands; they were re-read from the ATS range and are stored as ranges. See `docs/scraping/COMP.md` §3._

## 3. Jobs needing reconciliation (table-backed)

Rows are jobs with no comp or a single-point band (`min == max`), at companies the table covers. Per-company headings give the full count; the table shows up to `--max-per-company` rows. `table_backed: true` means a curated band exists for the company; it does not mean the band matches this exact level/team. `match` says how the band joined to the job (`location`, `any` for an unscoped band, or `company-only`). Missing-comp jobs at companies with **no** table entry are summarized in §4 instead (a per-job row would have no band to show).

### Cloudflare — 119 job(s)  
Table band: $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC)  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_cloudflare_7976246` | Cloudflare | Enterprise Customer Engineer, Singapore | Hybrid | N/A | — | $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC) | true | company-only |
| `gh_cloudflare_8227832` | Cloudflare | Data Center Design Engineer | Hybrid | N/A | — | $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC) | true | company-only |
| `gh_cloudflare_7956846` | Cloudflare | Enterprise Customer Engineer, Thailand | Hybrid | N/A | — | $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC) | true | company-only |
| `gh_cloudflare_8125865` | Cloudflare | 🔥 Systems Engineer | Hybrid | N/A | — | $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC) | true | company-only |
| `gh_cloudflare_8002300` | Cloudflare | Data Scientist | In-Office | N/A | — | $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC) | true | company-only |
| `gh_cloudflare_8095533` | Cloudflare | 🔥 GRC Team Intern (Fall 2026) | In-Office | N/A | — | $136K–$187K (Colorado, CO)<br>$150K–$206K (Washington, WA, Washington, DC) | true | company-only |
| _… 113 more_ | | | | | | | | |

### Astranis — 91 job(s)  
Table band: $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower)  
Source: live posting page · verified 2026-12-03

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_astranis_4597153006` | Astranis | Full Stack Engineer - Enterprise Systems | San Francisco | N/A | — | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | true | location |
| `gh_astranis_4718211006` | Astranis | Automation & Controls Engineering Associate (Summer 2027) | San Francisco | $100k | $100.1K | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | true | location |
| `gh_astranis_4718209006` | Astranis | Automation & Controls Engineering Associate (Winter 2027) | San Francisco | $100k | $100.1K | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | true | location |
| `gh_astranis_4718206006` | Astranis | Automation & Controls Engineering Intern (Summer 2027) | San Francisco | $60k | $60.3K | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | true | location |
| `gh_astranis_4718203006` | Astranis | Automation & Controls Engineering Intern (Winter 2027) | San Francisco | $60k | $60.3K | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | true | location |
| `gh_astranis_4597559006` | Astranis | 🔥 Harness Design Engineer Intern (Fall 2026) | San Francisco | N/A | — | $105K–$135K — Level I — full-time roles (interns are lower)<br>$125K–$160K — Level II — full-time roles (interns are lower) | true | location |
| _… 85 more_ | | | | | | | | |

### OpenAI — 52 job(s)  
Table band: $177K–$285K (San Francisco)  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_openai_a547274b-246c-41a0-8590-a874fcc6f28b` | OpenAI | 🔥 PCBA Manufacturing Engineer | US - Remote | N/A | — | $177K–$285K (San Francisco) | true | company-only |
| `ashby_openai_ce1a4c96-6eed-4167-a5c8-8e692cdc4c2e` | OpenAI | 🔥 Data Center Design Engineer, Electrical - Industrial Compute | San Francisco | N/A | — | $177K–$285K — Controls Engineer, BMS & EPMS | true | location |
| `ashby_openai_a6363571-e090-43a7-b758-ee3386a096c1` | OpenAI | 🔥 Software Engineer, Enterprise AI Platform | San Francisco | N/A | — | $177K–$285K — Controls Engineer, BMS & EPMS | true | location |
| `ashby_openai_6d545b2c-5697-4f38-affc-aaa309f5bb26` | OpenAI | 🔥 Advanced Packaging Reliability Engineer | San Francisco | N/A | — | $177K–$285K — Controls Engineer, BMS & EPMS | true | location |
| `ashby_openai_c59e2e83-59a6-45bc-82cd-665c6a8a5761` | OpenAI | 🔥 Data Engineer, Scaling Analytics | San Francisco | N/A | — | $177K–$285K — Controls Engineer, BMS & EPMS | true | location |
| `ashby_openai_43fb1de2-1d32-4841-a685-412bc7bd56b6` | OpenAI | 🔥 Maintenance Analyst, Data Center Delivery | San Francisco | N/A | — | $177K–$285K — Controls Engineer, BMS & EPMS | true | location |
| _… 46 more_ | | | | | | | | |

### Cerebras — 38 job(s)  
Table band: $136K–$280K — observed envelope, not a company-wide band  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_cerebras_20010f8f-5ede-469a-b432-c38dc223e11c` | Cerebras | Manufacturing Automation Engineer | Sunnyvale, CA | N/A | — | $136K–$280K — observed envelope, not a company-wide band | true | any |
| `ashby_cerebras_0322249e-e2d4-4e0a-9133-6f173000173a` | Cerebras | Manufacturing Linux Network Engineer | Sunnyvale, CA | N/A | — | $136K–$280K — observed envelope, not a company-wide band | true | any |
| `ashby_cerebras_2b22599f-b1ee-46ef-8684-1475bc49bac0` | Cerebras | 🔥 Cloud Infrastructure Engineer | Sunnyvale, CA | N/A | — | $136K–$280K — observed envelope, not a company-wide band | true | any |
| `ashby_cerebras_d114d16b-3c5f-44a1-9a15-26b37fb45369` | Cerebras | 🔥 Detection and Response Platform Engineer | Sunnyvale, CA | N/A | — | $136K–$280K — observed envelope, not a company-wide band | true | any |
| `ashby_cerebras_61cb76d6-0e5f-43d1-ad2e-a282a84e0d21` | Cerebras | ERP Engineer - Business Systems | Sunnyvale, CA | N/A | — | $136K–$280K — observed envelope, not a company-wide band | true | any |
| `ashby_cerebras_6e29f4f0-ef04-4507-8512-a007e1455cb0` | Cerebras | Datacenter Engineer - Norway | Norway | N/A | — | $136K–$280K — observed envelope, not a company-wide band | true | any |
| _… 32 more_ | | | | | | | | |

### Redwood Materials — 36 job(s)  
Table band: $152.5K–$342.5K (San Francisco)  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_redwoodmaterials_6116835004` | Redwood Materials | 🔥 Associate Controls Engineer | Ridgeville, South Carolina, United States | N/A | — | $152.5K–$342.5K (San Francisco) | true | company-only |
| `gh_redwoodmaterials_6226240004` | Redwood Materials | Controls Engineer | McCarran, NV | N/A | — | $152.5K–$342.5K (San Francisco) | true | company-only |
| `gh_redwoodmaterials_6133788004` | Redwood Materials | Controls Technician | McCarran, NV | N/A | — | $152.5K–$342.5K (San Francisco) | true | company-only |
| `gh_redwoodmaterials_6103562004` | Redwood Materials | 🔥 Systems Engineer, Industrial Infrastructure | McCarran, NV | N/A | — | $152.5K–$342.5K (San Francisco) | true | company-only |
| `gh_redwoodmaterials_6099577004` | Redwood Materials | 🔥 Software Engineer - ML/Computer Vision (Battery Sorting) | McCarran, NV; San Francisco, California, United States | N/A | — | $152.5K–$342.5K — Power Electronics Controls / Software Validation Engineer, Energy Storage | true | location |
| `gh_redwoodmaterials_6126785004` | Redwood Materials | Test Automation Engineer Intern - Fall 2026 | San Francisco, California, United States | N/A | — | $152.5K–$342.5K — Power Electronics Controls / Software Validation Engineer, Energy Storage | true | location |
| _… 30 more_ | | | | | | | | |

### Etched — 34 job(s)  
Table band: $175K–$350K — Supercomputing Engineer, Fleet Software; on-site  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_etched_4cd00190-49b5-44a5-b457-e3f4e3d1c2e8` | Etched | Capital Projects - Electrical Infrastructure Engineer | San Jose | N/A | — | $175K–$350K — Supercomputing Engineer, Fleet Software; on-site | true | location |
| `ashby_etched_15fa07f2-b1e9-43dd-8e9f-47854633c626` | Etched | Site Reliability Engineer - Fleet Command & Control | San Jose | N/A | — | $175K–$350K — Supercomputing Engineer, Fleet Software; on-site | true | location |
| `ashby_etched_e593a2f6-8f0b-4328-9fd9-b0ff85cf0827` | Etched | Manufacturing Test Engineer (Taiwan) | Taoyuan | N/A | — | $175K–$350K (San Jose) | true | company-only |
| `ashby_etched_b4ad6323-3d69-4881-a2db-e3967afbae65` | Etched | Infrastructure Engineer - Labs | San Jose | N/A | — | $175K–$350K — Supercomputing Engineer, Fleet Software; on-site | true | location |
| `ashby_etched_5e24c2af-4911-43be-b961-9396d40ad473` | Etched | Research Engineer, RL Frontiers | San Jose | $400k | $400K | $175K–$350K — Supercomputing Engineer, Fleet Software; on-site | true | location |
| `ashby_etched_9a3eed83-b5b2-4ac4-a2d4-9dc9dd734869` | Etched | 🔥 Post-Silicon Validation Engineer | San Jose | N/A | — | $175K–$350K — Supercomputing Engineer, Fleet Software; on-site | true | location |
| _… 28 more_ | | | | | | | | |

### Zoox — 33 job(s)  
Table band: $196K–$242K — Automation Engineer, Compute Software Performance  
Source: live posting page · verified 2026-11-27

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `lever_zoox_7bf2a9b3-8aa5-4950-b8b8-14306ef1069f` | Zoox | Program Tooling & Analytics Developer | Foster City, CA | N/A | — | $196K–$242K — Automation Engineer, Compute Software Performance | true | location |
| `lever_zoox_8b32157b-ab44-4078-85ea-1d8d7b747a20` | Zoox | Software Engineer Intern, Software Systems [Summer 2027] | Foster City, CA | N/A | — | $196K–$242K — Automation Engineer, Compute Software Performance | true | location |
| `lever_zoox_f35b2447-360f-4945-8ae8-16870e8d7558` | Zoox | Information Technology & Applications Intern [Summer 2027] | Foster City, CA | N/A | — | $196K–$242K — Automation Engineer, Compute Software Performance | true | location |
| `lever_zoox_0168ad29-2fd8-4c91-865c-b9fff8aa30c1` | Zoox | AI Engineering Intern, Operational Safety [Summer 2027] | Foster City, CA | N/A | — | $196K–$242K — Automation Engineer, Compute Software Performance | true | location |
| `lever_zoox_85c6aec7-8da2-445d-9c4d-812365dbce97` | Zoox | Data Science Intern [Summer 2027] | Foster City, CA | N/A | — | $196K–$242K — Automation Engineer, Compute Software Performance | true | location |
| `lever_zoox_0f42ac76-3821-4805-8b59-446477d1e1db` | Zoox | Data Scientist Intern [Summer 2027] | Foster City, CA | N/A | — | $196K–$242K — Automation Engineer, Compute Software Performance | true | location |
| _… 27 more_ | | | | | | | | |

### Relativity Space — 28 job(s)  
Table band: $130K–$196K (Long Beach)  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_relativity_8716117002` | Relativity Space | Instrumentation & Controls Technician III | Cape Canaveral, Florida, United States | N/A | — | $130K–$196K (Long Beach) | true | company-only |
| `gh_relativity_8653031002` | Relativity Space | Avionics Test Systems Engineer, Ground Systems | Long Beach, California, United States | N/A | — | $130K–$196K — SWE II / Systems Integration Engineer II; 2+ yrs | true | location |
| `gh_relativity_8367604002` | Relativity Space | Propulsion Integration & Test Engineer II, First Shift | Long Beach, California | N/A | — | $130K–$196K — SWE II / Systems Integration Engineer II; 2+ yrs | true | location |
| `gh_relativity_8523502002` | Relativity Space | Fluids Analyst I, Combustion Devices | Long Beach, California | N/A | — | $130K–$196K — SWE II / Systems Integration Engineer II; 2+ yrs | true | location |
| `gh_relativity_8568918002` | Relativity Space | Fluid Systems Engineer II | Long Beach, California | N/A | — | $130K–$196K — SWE II / Systems Integration Engineer II; 2+ yrs | true | location |
| `gh_relativity_8843650002` | Relativity Space | IT Associate II (Stennis, MS) | Stennis Space Center, Mississippi, United States | N/A | — | $130K–$196K (Long Beach) | true | company-only |
| _… 22 more_ | | | | | | | | |

### Snowflake — 28 job(s)  
Table band: $160K–$230K (Bellevue)  
Source: live posting page · verified 2026-11-27

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_snowflake_c6737b02-5f22-489c-8565-659fd1e5051a` | Snowflake | 🔥 Cloud Partner Solutions Engineer (Microsoft Azure) | US, Remote | N/A | — | $160K–$230K (Bellevue) | true | company-only |
| `ashby_snowflake_93e0949a-bf76-467e-a8e1-b771c32ad7fe` | Snowflake | 🔥 Account Engineer - Public Sector/SLED | US-IL-Remote | N/A | — | $160K–$230K (Bellevue) | true | company-only |
| `ashby_snowflake_22c61c00-65a5-4952-9a02-d897d4960437` | Snowflake | 🔥 Software Engineer - Openflow | US-CA-Menlo Park | N/A | — | $160K–$230K (Bellevue) | true | company-only |
| `ashby_snowflake_e4c75616-b76c-414a-9b59-af7bacb0d0c6` | Snowflake | 🔥 Implementation Engineer, Observe | US-NY-New York | N/A | — | $160K–$230K (Bellevue) | true | company-only |
| `ashby_snowflake_39adf5ae-cf36-4f67-9509-e1fb8e9e085a` | Snowflake | 🔥 Solution Engineer | AU-Melbourne | N/A | — | $160K–$230K (Bellevue) | true | company-only |
| `ashby_snowflake_4137a948-1e5a-4b5d-bc20-cc34332b7b69` | Snowflake | 🔥 Solution Engineer | IL-Tel Aviv-MSO | N/A | — | $160K–$230K (Bellevue) | true | company-only |
| _… 22 more_ | | | | | | | | |

### Neuralink — 22 job(s)  
Table band: $128K–$281K — SWE, BCI Applications; junior-to-senior  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_neuralink_5469298003` | Neuralink | Software Engineer Intern, Infrastructure | South San Francisco, California, United States | $72k | $72.8K | $128K–$281K — SWE, BCI Applications; junior-to-senior | true | location |
| `gh_neuralink_8197808003` | Neuralink | Electrical Test Engineer Intern | South San Francisco, California, United States | $72k | $72.8K | $128K–$281K — SWE, BCI Applications; junior-to-senior | true | location |
| `gh_neuralink_6607398003` | Neuralink | Electrical Engineer Intern, Robotics and Surgery Engineering | South San Francisco, California, United States | $72k | $72.8K | $128K–$281K — SWE, BCI Applications; junior-to-senior | true | location |
| `gh_neuralink_7702527003` | Neuralink | Electrical Engineer Intern, Implant Embedded Systems | Austin, Texas, United States; South San Francisco, California, United States | $72k | $72.8K | $128K–$281K — SWE, BCI Applications; junior-to-senior | true | location |
| `gh_neuralink_6340282003` | Neuralink | Manufacturing Technician, R1 Surgical Robot | South San Francisco, California, United States | $56k | $56.2K | $128K–$281K — SWE, BCI Applications; junior-to-senior | true | location |
| `gh_neuralink_7090489003` | Neuralink | Digital IC Design Engineer Intern | South San Francisco, California, United States | $72k | $72.8K | $128K–$281K — SWE, BCI Applications; junior-to-senior | true | location |
| _… 16 more_ | | | | | | | | |

### Figure AI — 19 job(s)  
Table band: $130K–$250K — Software Integration Engineer  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_figureai_4703944006` | Figure AI | Test Development Engineer — Actuation Systems | San Jose, CA | N/A | — | $130K–$250K — Software Integration Engineer | true | any |
| `gh_figureai_4626247006` | Figure AI | Systems Integration Engineer - Actuation Systems | San Jose, CA | $150k | $150K | $130K–$250K — Software Integration Engineer | true | any |
| `gh_figureai_4710288006` | Figure AI | IT Client Engineer | San Jose, CA | N/A | — | $130K–$250K — Software Integration Engineer | true | any |
| `gh_figureai_4612612006` | Figure AI | Systems Integration Engineer - Hand Subsystem | San Jose, CA | $150k | $150K | $130K–$250K — Software Integration Engineer | true | any |
| `gh_figureai_4612710006` | Figure AI | 🔥 Electrical Systems Integration Engineer – Power Systems | San Jose, CA | N/A | — | $130K–$250K — Software Integration Engineer | true | any |
| `gh_figureai_4674754006` | Figure AI | AI Training Infrastructure Engineer – Humanoid Whole Body Control | San Jose, CA | $150k | $150K | $130K–$250K — Software Integration Engineer | true | any |
| _… 13 more_ | | | | | | | | |

### Anthropic — 18 job(s)  
Table band: $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_anthropic_5238606008` | Anthropic | Software Engineer, RL Data | San Francisco, CA \| New York City, NY | N/A | — | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | true | location |
| `gh_anthropic_5388612008` | Anthropic | Software Engineer, Infrastructure, Interpretability | San Francisco, CA | N/A | — | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | true | location |
| `gh_anthropic_5212119008` | Anthropic | 🔥 Data Scientist, Supply | San Francisco, CA \| New York City, NY \| Seattle, WA | N/A | — | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | true | location |
| `gh_anthropic_5223916008` | Anthropic | 🔥 Design Engineer, Web | Remote-Friendly (Travel-Required) \| San Francisco, CA \| New York City, NY | N/A | — | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | true | location |
| `gh_anthropic_5416016008` | Anthropic | Head of Compute Supply Chain | San Francisco, CA \| New York City, NY | N/A | — | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | true | location |
| `gh_anthropic_5255853008` | Anthropic | IT Systems Engineer, Client Platform Engineer | Boston, MA; New York City, NY; Remote-Friendly (Travel-Required) \|  Washington, DC | N/A | — | $320K–$405K — modal SWE band; SWE postings observed $280K–$850K, all roles $95K–$850K | true | location |
| _… 12 more_ | | | | | | | | |

### Notion — 14 job(s)  
Table band: $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_notion_5b15697c-fa91-4511-9482-c98a6ff29f90` | Notion | 🔥 Software Engineer Intern (Fall 2026) | San Francisco, California | N/A | — | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | true | location |
| `ashby_notion_43ffba97-b64a-4c6a-ac13-c803253c9413` | Notion | Software Engineering Intern, Frontend (Summer 2027) | New York, New York | $118k | $118.6K | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | true | location |
| `ashby_notion_6ccbc30c-2de0-4395-af14-3641cd15961b` | Notion | 🔥 Governance, Risk, and Compliance Intern (Fall 2026) | San Francisco, California | N/A | — | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | true | location |
| `ashby_notion_3fba1c39-c5cb-47d7-9ad2-1cec4d7e9d0c` | Notion | Software Engineer Intern (Summer 2027) | San Francisco, California | $118k | $118.6K | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | true | location |
| `ashby_notion_e66c6658-9e65-4c58-8db2-844628b6e8f8` | Notion | Software Engineer Intern (Winter 2027) | San Francisco, California | $118k | $118.6K | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | true | location |
| `ashby_notion_53fb4637-d1d6-4411-8a87-52865db5a11c` | Notion | 🔥 Software Engineer, Product Analytics Platform | San Francisco, California | N/A | — | $230K–$280K — SWE, Infrastructure Security, IC4; SF/NY | true | location |
| _… 8 more_ | | | | | | | | |

### Pure Storage — 14 job(s)  
Table band: $208.8K–$255.2K (Santa Clara)  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_purestorage_7644129` | Pure Storage | Applied AI Engineer | Remote, United States | N/A | — | $208.8K–$255.2K (Santa Clara) | true | company-only |
| `gh_purestorage_7261014` | Pure Storage | Product Quality Engineer | Santa Clara, California | N/A | — | $208.8K–$255.2K — Server Test Engineer | true | location |
| `gh_purestorage_8084209` | Pure Storage | Software Engineer - DDI Solution | Dallas, Texas | N/A | — | $208.8K–$255.2K (Santa Clara) | true | company-only |
| `gh_purestorage_8022033` | Pure Storage | Product Quality Engineer | Fountain Valley, California | N/A | — | $208.8K–$255.2K (Santa Clara) | true | company-only |
| `gh_purestorage_7985390` | Pure Storage | Production Engineer | Santa Clara, California | N/A | — | $208.8K–$255.2K — Server Test Engineer | true | location |
| `gh_purestorage_7902164` | Pure Storage | Power Supply Engineer | Santa Clara, California | N/A | — | $208.8K–$255.2K — Server Test Engineer | true | location |
| _… 8 more_ | | | | | | | | |

### SambaNova — 11 job(s)  
Table band: $131.2K–$196.8K — Cloud Platform Engineer, New Grad  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_sambanovasystems_6271352004` | SambaNova | Cloud Platform Engineer Intern (San Jose) | San Jose, California, United States | N/A | — | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | true | location |
| `gh_sambanovasystems_6271345004` | SambaNova | DFT Engineer Intern | Austin, Texas, United States; San Jose, California, United States | N/A | — | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | true | location |
| `gh_sambanovasystems_6270727004` | SambaNova | Runtime Engineer Intern | Austin, Texas, United States; San Jose, California, United States | N/A | — | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | true | location |
| `gh_sambanovasystems_6271289004` | SambaNova | ML Infrastructure Engineer Intern | Austin, Texas, United States; San Jose, California, United States | N/A | — | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | true | location |
| `gh_sambanovasystems_6271200004` | SambaNova | Post-Silicon Validation Engineer Intern | Austin, Texas, United States; San Jose, California, United States | N/A | — | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | true | location |
| `gh_sambanovasystems_6271328004` | SambaNova | RTL Design Engineer Intern | Austin, Texas, United States; San Jose, California, United States | N/A | — | $131.2K–$196.8K — Cloud Platform Engineer, New Grad | true | location |
| _… 5 more_ | | | | | | | | |

### Sunday Robotics — 10 job(s)  
Table band: $150K–$300K — Robotics Systems Software Integration Engineer; on-site  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_sunday_9101a1d5-c981-403e-b8a3-91c2eb198916` | Sunday Robotics | 🔥 System Software Engineer — GPU & Accelerated Compute | Redwood City, CA | N/A | — | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | true | location |
| `ashby_sunday_cb2b2d40-fce9-4303-8330-d91c436d9fee` | Sunday Robotics | 🔥 Developer Infrastructure Engineer | Redwood City, CA | N/A | — | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | true | location |
| `ashby_sunday_08feb65a-08b0-462d-aebf-4f0239a16ed8` | Sunday Robotics | 🔥 Manufacturing Engineering Intern (Fall 2026) | Redwood City, CA | N/A | — | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | true | location |
| `ashby_sunday_fc993997-fb7f-4977-bdff-f09c51d96bf6` | Sunday Robotics | Manufacturing Engineering Intern (Winter 2027) | Redwood City, CA | $72k | $72.8K | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | true | location |
| `ashby_sunday_89bc861e-3730-4d0e-8314-beff86ae4014` | Sunday Robotics | Assembly Associate | Redwood City, CA | $66k | $66.6K | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | true | location |
| `ashby_sunday_438e399c-2976-4897-b796-1f1daba2be50` | Sunday Robotics | Robotics Systems Engineering Intern - Spring 2027 | Redwood City, CA | $72k | $72.8K | $150K–$300K — Robotics Systems Software Integration Engineer; on-site | true | location |
| _… 4 more_ | | | | | | | | |

### Ramp — 8 job(s)  
Table band: $168K–$324.5K — SWE, Production Engineering  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_ramp_d818443f-d4c5-4eab-892d-3715a935c165` | Ramp | 🔥 Software Engineer, Banking | New York, NY (HQ) | N/A | — | $168K–$324.5K — SWE, Production Engineering | true | any |
| `ashby_ramp_acf6b28d-767f-483f-8ff2-114620cd7e04` | Ramp | Software Engineering Intern, Backend | New York, NY (HQ) | $150k | $150K | $168K–$324.5K — SWE, Production Engineering | true | any |
| `ashby_ramp_a13ae586-f4cb-4385-8822-c42b9b54ed74` | Ramp | Software Engineering Intern, Frontend | New York, NY (HQ) | $150k | $150K | $168K–$324.5K — SWE, Production Engineering | true | any |
| `ashby_ramp_b39ceb08-a0a7-4f8b-a760-2fb88e209956` | Ramp | Applied Scientist Intern | New York, NY (HQ) | $150k | $150K | $168K–$324.5K — SWE, Production Engineering | true | any |
| `ashby_ramp_dbc6e470-3ec3-4605-b511-8ae166fea7b9` | Ramp | 🔥 Software Engineer, GTM Platform | San Francisco, CA | N/A | — | $168K–$324.5K — SWE, Production Engineering | true | any |
| `ashby_ramp_1c8e2b03-fcb3-4949-9113-07812f138eb6` | Ramp | 🔥 Employee Lifecycle Analyst | New York, NY (HQ) | N/A | — | $168K–$324.5K — SWE, Production Engineering | true | any |
| _… 2 more_ | | | | | | | | |

### Astera Labs — 7 job(s)  
Table band: $148.5K–$255K (San Jose)  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_asteralabs_4649842005` | Astera Labs | DFT Engineer | Tel Aviv-Yafo, Tel Aviv District, Israel | N/A | — | $148.5K–$255K (San Jose) | true | company-only |
| `gh_asteralabs_4749766005` | Astera Labs | DFT Engineer | Haifa District, Israel | N/A | — | $148.5K–$255K (San Jose) | true | company-only |
| `gh_asteralabs_4724488005` | Astera Labs | 🔥 System Validation Engineer Intern | San Jose, California, United States | $72k | $72.8K | $148.5K–$255K — System Validation Engineer, All Levels; ~$201K midpoint | true | location |
| `gh_asteralabs_4705844005` | Astera Labs | Junior Physical Design Engineer | Tel Aviv-Yafo, Tel Aviv District, Israel | N/A | — | $148.5K–$255K (San Jose) | true | company-only |
| `gh_asteralabs_4701302005` | Astera Labs | Junior Design Verification Engineer | Tel Aviv-Yafo, Tel Aviv District, Israel | N/A | — | $148.5K–$255K (San Jose) | true | company-only |
| `gh_asteralabs_4724684005` | Astera Labs | System Validation Engineer | Haifa District, Israel | N/A | — | $148.5K–$255K (San Jose) | true | company-only |
| _… 1 more_ | | | | | | | | |

### Skild AI — 7 job(s)  
Table band: $100K–$300K — Robotics Application Engineer; very wide posted band  
Source: live posting page · verified 2026-11-27

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_skildai-careers_5465556008` | Skild AI | Software Engineer, Robot Integration and Test | San Mateo, CA | N/A | — | $100K–$300K — Robotics Application Engineer; very wide posted band | true | location |
| `gh_skildai-careers_4483871008` | Skild AI | Full Stack Developer | San Mateo, CA | N/A | — | $100K–$300K — Robotics Application Engineer; very wide posted band | true | location |
| `gh_skildai-careers_5453536008` | Skild AI | Robotics Engineer, Teleoperation | San Mateo, CA | N/A | — | $100K–$300K — Robotics Application Engineer; very wide posted band | true | location |
| `gh_skildai-careers_5471524008` | Skild AI | Founding Brand Design Intern | San Mateo, CA | N/A | — | $100K–$300K — Robotics Application Engineer; very wide posted band | true | location |
| `gh_skildai-careers_5162584008` | Skild AI | Robotics Engineer, Deployment & Testing - San Mateo | San Mateo, CA | N/A | — | $100K–$300K — Robotics Application Engineer; very wide posted band | true | location |
| `gh_skildai-careers_5239930008` | Skild AI | Computer Vision AI & ML Engineer | San Mateo, CA | N/A | — | $100K–$300K — Robotics Application Engineer; very wide posted band | true | location |
| _… 1 more_ | | | | | | | | |

### Sierra — 6 job(s)  
Table band: $230K–$390K — Software Engineer, Security (office not recorded in log)  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_sierra_34b31b67-268c-4270-b48f-72e59064c96e` | Sierra | Software Engineer Intern, Agent (Summer 2027) | San Francisco, CA | N/A | — | $230K–$390K — Software Engineer, Security (office not recorded in log) | true | any |
| `ashby_sierra_ef896ee9-e903-4a1f-84c2-537373cb9081` | Sierra | Research Intern | San Francisco, CA | N/A | — | $230K–$390K — Software Engineer, Security (office not recorded in log) | true | any |
| `ashby_sierra_3f6911c0-b49b-4d8e-a434-4064df2cde44` | Sierra | Software Engineer, Web Platform | San Francisco, CA | N/A | — | $230K–$390K — Software Engineer, Security (office not recorded in log) | true | any |
| `ashby_sierra_c729c633-0376-436e-8f2b-1501088b85b0` | Sierra | Software Engineer, Agent - Retail | San Francisco, CA | N/A | — | $230K–$390K — Software Engineer, Security (office not recorded in log) | true | any |
| `ashby_sierra_64219d65-4f2e-495c-9109-71e6cdacb91a` | Sierra | Software Engineer, Agent | Stockholm | N/A | — | $230K–$390K — Software Engineer, Security (office not recorded in log) | true | any |
| `ashby_sierra_ddae4a0c-2f6c-4cc3-80aa-da74a0dd667a` | Sierra | Research Engineer, Applied Research | San Francisco, CA | N/A | — | $230K–$390K — Software Engineer, Security (office not recorded in log) | true | any |

### Lambda Labs — 4 job(s)  
Table band: $255K–$340K (San Francisco, San Jose, SF, Bay Area)<br>$230K–$306K (Bellevue)  
Source: live posting page · verified 2026-11-24

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_lambda_aedcfc9e-c2ad-4e69-8962-1ffe1f455ba1` | Lambda Labs | 🔥 Data Center Facility Telemetry & Controls Engineer | Remote, USA | N/A | — | $255K–$340K (San Francisco, San Jose, SF, Bay Area)<br>$230K–$306K (Bellevue) | true | company-only |
| `ashby_lambda_79ae66ab-d6f1-4745-8e51-f9401eac9f5c` | Lambda Labs | 🔥 Data Center Deployment Logistics Technician | Remote, USA | N/A | — | $255K–$340K (San Francisco, San Jose, SF, Bay Area)<br>$230K–$306K (Bellevue) | true | company-only |
| `ashby_lambda_0f94de99-5027-4cae-a6d4-757eef2845b6` | Lambda Labs | 🔥 Software Engineer - Compute | San Francisco Office (Fremont St) | N/A | — | $255K–$340K — Software Engineer, Data Center Tooling | true | location |
| `ashby_lambda_621d960f-3d62-430b-b397-0fb43bb7e17c` | Lambda Labs | 🔥 Software Engineer - Fleet Orchestration | San Francisco Office (Fremont St) | N/A | — | $255K–$340K — Software Engineer, Data Center Tooling | true | location |

### Nscale — 4 job(s)  
Table band: $130K–$200K (Houston, New York, San Francisco, Seattle)  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_nscaleoperationsukltd_4906421101` | Nscale | Project Controls Coordinator - Portugal | Portugal | N/A | — | $130K–$200K (Houston, New York, San Francisco, Seattle) | true | company-only |
| `gh_nscaleoperationsukltd_4834754101` | Nscale | Data Engineer | US | N/A | — | $130K–$200K (Houston, New York, San Francisco, Seattle) | true | company-only |
| `gh_nscaleoperationsukltd_4866088101` | Nscale | Accounts Payable Analyst – PTP | Norway | N/A | — | $130K–$200K (Houston, New York, San Francisco, Seattle) | true | company-only |
| `gh_nscaleoperationsukltd_4956323101` | Nscale | Data Center Physical Security Engineer (US) | Houston; New York; San Francisco; Seattle | N/A | — | $130K–$200K — Site Reliability Engineer; HPC/GPU Systems 100K-140K, early-career 80K-130K | true | location |

### Retell AI — 4 job(s)  
Table band: $180K–$300K — Applied AI Engineer (Customer Facing)  
Source: live posting page · verified 2026-11-27

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_retell-ai_538ecfa9-2315-42a6-89cc-3cae52165526` | Retell AI | 🔥 Software Engineer | San Francisco Bay Area | N/A | — | $180K–$300K — Applied AI Engineer (Customer Facing) | true | location |
| `ashby_retell-ai_b0d780eb-df25-49d0-859a-915de204a2f2` | Retell AI | 🔥 Research Scientist - LLM | San Francisco Bay Area | N/A | — | $180K–$300K — Applied AI Engineer (Customer Facing) | true | location |
| `ashby_retell-ai_7dbe5404-e08c-4c62-99dc-ef050534d029` | Retell AI | 🔥 Research Scientist - Audio | San Francisco Bay Area | N/A | — | $180K–$300K — Applied AI Engineer (Customer Facing) | true | location |
| `ashby_retell-ai_9515b331-91af-401b-a6dd-569ef40c5b48` | Retell AI | Forward Deployed Engineer, Intern | San Francisco Bay Area | N/A | — | $180K–$300K — Applied AI Engineer (Customer Facing) | true | location |

### Cohere — 3 job(s)  
Table band: CA$250K–CA$400K — SWE, GPU Infrastructure — Canada band  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_cohere_52a2b83b-7537-4e88-af7b-e4e9630a96e0` | Cohere | Forward Deployed Engineer, Infrastructure Specialist (Public Sector) | Ottawa | N/A | — | CA$250K–CA$400K — SWE, GPU Infrastructure — Canada band | true | location |
| `ashby_cohere_556467eb-3dc8-46e2-b015-277872210997` | Cohere | Forward Deployed Engineer, Sovereign AI | Ottawa | N/A | — | CA$250K–CA$400K — SWE, GPU Infrastructure — Canada band | true | location |
| `ashby_cohere_9be116c1-c1df-49bd-8e90-31d41b62645f` | Cohere | Public Sector Delivery Analyst | Ottawa | N/A | — | CA$250K–CA$400K — SWE, GPU Infrastructure — Canada band | true | location |

### Modal — 3 job(s)  
Table band: $200K–$300K (New York)  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_modal_c85a3e3d-f1a5-479d-91e3-9e0b34279a82` | Modal | 🔥 Forward Deployed Engineer - Systems | Stockholm | N/A | — | $200K–$300K (New York) | true | company-only |
| `ashby_modal_38888294-6bc7-4dab-b072-6d0f0c2ed79a` | Modal | ML Research Intern | New York | $180k | $180K | $200K–$300K — Infrastructure Security Engineer | true | location |
| `ashby_modal_0d9c249b-f305-4b0e-b325-3242ac7274e7` | Modal | Forward Deployed Engineer - ML | Stockholm | N/A | — | $200K–$300K (New York) | true | company-only |

### ClickHouse — 2 job(s)  
Table band: $230K–$260K (US Premium)<br>$190K–$220K (elsewhere)  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_clickhouse_11642227-5e2f-493c-8473-865e893d1d84` | ClickHouse | Incident Response Security Engineer | United States | N/A | — | $230K–$260K (US Premium)<br>$190K–$220K (elsewhere) | true | company-only |
| `ashby_clickhouse_8b103ce1-06d7-4442-8faf-e977df75ef85` | ClickHouse | Incident Response Security Engineer | United States | N/A | — | $230K–$260K (US Premium)<br>$190K–$220K (elsewhere) | true | company-only |

### Fireworks AI — 1 job(s)  
Table band: $200K–$290K — AI Product Engineer, Nexus; hybrid MWF  
Source: live posting page · verified 2026-11-26

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_fireworks_0628f651-a8f6-4ef9-beec-6f31c3268c85` | Fireworks AI | 🔥 Head of GTM Engineering & Systems | San Mateo | N/A | — | $200K–$290K — AI Product Engineer, Nexus; hybrid MWF | true | location |

### Thinking Machines Lab — 1 job(s)  
Table band: $300K–$350K — SWE, Evaluation Platform / Infra; on-site SF/NY  
Source: jobs_agg posted band · verified 2026-12-05

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_thinkingmachines_b6286930-aba7-4a52-b298-53f948cd9ce8` | Thinking Machines Lab | 🔥 Endpoint Engineer, IT | San Francisco | N/A | — | $300K–$350K — SWE, Evaluation Platform / Infra; on-site SF/NY | true | location |

### Vast.ai — 1 job(s)  
Table band: $165K–$260K — SWE, Security; on-site Westwood LA  
Source: live posting page · verified 2026-11-28

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `ashby_vastai_ba5b5e92-730c-46ae-819d-df3cb4a140f9` | Vast.ai | QA Engineer (Software) | Los Angeles | $83k | $83.2K | $165K–$260K — SWE, Security; on-site Westwood LA | true | location |

### Vercel — 1 job(s)  
Table band: $156.8K–$235.2K — SWE, CDN Content; 100% telecommuting permitted, hybrid SF  
Source: live posting page · verified 2026-11-27

| Job ID | Company | Title | Location | Current salary_display | Posted min–max | Table band | table_backed | match |
|---|---|---|---|---|---|---|---|---|
| `gh_vercel_6150691004` | Vercel | Software Engineer, Runtimes | Hybrid - San Francisco | N/A | — | $156.8K–$235.2K — SWE, CDN Content; 100% telecommuting permitted, hybrid SF | true | location |

## 4. Curation backlog (missing comp, no table entry)

Companies with the most missing-comp jobs that are NOT in `comp_bands.yaml`. Add a verified band here when a posting page is checked.

| Company | Missing-comp jobs | Total jobs | Sample title |
|---|---|---|---|
| SpaceX | 590 | 1397 | Automation & Controls Engineer, Infrastructure & Utility (Starship) |
| Anduril | 209 | 1126 | SCADA Engineer |
| Palantir | 168 | 168 | Web Design Engineer |
| Stripe | 89 | 106 | Security Engineer |
| xAI | 62 | 118 | 🔥 Operational Technology Engineer |
| Varda Space | 56 | 108 | Real-Time Software Automation and Controls Engineer - Beckhoff |
| Equinix | 40 | 40 | Data Critical Facilities (HVAC/Electrical) |
| Mach Industries | 38 | 38 | 🔥 Factory Automation Engineer |
| NVIDIA | 38 | 38 | System Test Engineer |
| Bedrock Robotics | 37 | 37 | 🔥 Developer Platform Engineer |
| QTS Data Centers | 37 | 40 | DCIM Engineer III |
| Scout Motors | 35 | 115 | 🔥 Specialist Plant Engineering - Electrics Automation |
| Cursor | 34 | 44 | 🔥 Software Engineer, ML Data Systems |
| REGENT | 32 | 32 | Test Engineering Intern (Summer) |
| Nebius | 29 | 51 | Chief Power Engineer (Data Centers) |
| ElevenLabs | 25 | 25 | 🔥 Enterprise Solutions Engineer - Nordics |
| Supabase | 24 | 24 | 🔥 Anti Abuse Engineer |
| Physical Intelligence | 23 | 23 | Mechatronics Intern |
| Bandwidth | 21 | 21 | VoIP Engineer |
| Neo4j | 21 | 23 | Software Engineer - IAM, Aura |
| Epic Games | 20 | 25 | Web Engineer Intern |
| Databricks | 19 | 44 | Specialist Solutions Architect - Data Warehousing (Healthcare & Life Sciences) |
| TensorWave | 19 | 19 | 🔥 DevOps Engineer - Platform Integrations |
| Cognition | 18 | 24 | Network Engineer |
| Hut 8 | 18 | 18 | Electrical Engineering Intern, Data Center Infrastructure |
| _… 120 more companies_ | | | |

## 5. Midpoint-display examples (why `salary_display` is not a range)

| Company | Title | Posted min–max | Display |
|---|---|---|---|
| Hadrian | Machine Controls & Data Integration System Engineer, Additive Manufacturing | $135K–$220K | $177k |
| 1X | Controls Engineer Factory Automation | $140K–$220K | $180k |
| Anduril | Controls Engineer, Manufacturing Automation | $132K–$175K | $153k |
| Anduril | Controls Engineer 2nd shift, Manufacturing Automation | $132K–$175K | $153k |
| OpenAI | Controls Engineer, BMS & EPMS | $177K–$285K | $231k |
| Anduril | Automation Engineer, General | $115K–$171K | $143k |
| Hadrian | Automation Controls Engineer | $154K–$266K | $210k |
| Hadrian | Automation Controls Engineer | $154K–$266K | $210k |
| SpaceX | Automation & Controls Engineer (Starlink) | $100K–$135K | $117k |
| SpaceX | Automation & Controls Engineer (Starlink Optical Products) | $100K–$135K | $117k |

---

**Rules for readers:** use `salary_min`/`salary_max` from the feed when both are present; never quote `salary_display` as a posted band. When the feed has no comp, cite the table band as a reference, not as the posting's offer. Re-verify any band on the live posting page before a negotiation.
