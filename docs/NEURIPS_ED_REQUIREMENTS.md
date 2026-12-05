# NeurIPS Evaluations & Datasets (E&D) track: submission requirements for a 2027 paper

Researched 2026-12-04. Read-only: nothing was signed into, submitted or registered.

## Status of the 2027 call

- **There is no 2027 call yet.** `neurips.cc/Conferences/2027/CallForEvaluationsDatasets`, `/Conferences/2027` and `/Conferences/2027/Dates` all return HTTP 404 today.
- The official Future Meetings page lists 2027 only as "Europe", with no city or dates.
- **No 2027 rule changes are officially announced.** The two reflection posts published today (E&D track and Main Track, both 2026-12-04) list only *considerations* for future years (see the 2027 rows at the end of the table).
- A third-party deadline calendar gives 2027 dates of abstract 14 May and paper 21 May (AoE). This does not appear on any official page, so treat it as unconfirmed.
- **Every rule below is from the 2026 cycle unless the Year column says otherwise.** All of them must be re-checked when the 2027 call appears. The 2027 style file will presumably be `neurips_2027.sty`, but that is an inference.

## (a) Requirements table

Abbreviations for sources:
- **CFP-ED**: https://neurips.cc/Conferences/2026/CallForEvaluationsDatasets
- **FAQ**: https://neurips.cc/Conferences/2026/EvaluationsDatasetsFAQ (updated 7 Apr 2026)
- **HOST**: https://neurips.cc/Conferences/2026/EvaluationsDatasetsHosting
- **REV**: https://neurips.cc/Conferences/2026/EvaluationsDatasetsReviewerGuidelines
- **HB**: https://neurips.cc/Conferences/2026/MainTrackHandbook (V2026.3)
- **CFP-MAIN**: https://neurips.cc/Conferences/2026/CallForPapers
- **CHK**: https://neurips.cc/public/guides/PaperChecklist (2026)
- **RAI-BLOG**: https://blog.neurips.cc/2026/05/04/responsible-ai-metadata-requirements-for-the-evaluations-and-datasets-track-neurips-2026/
- **RAI-GUIDE**: the NeurIPS E&D RAI guideline, a Google Doc linked from HOST: https://docs.google.com/document/d/179uI7VYEbm9KbN0HBlktjX3x6Mc5Pj-HYtegfvziqtM
- **SCOPE-BLOG**: https://blog.neurips.cc/2026/03/23/introducing-the-evaluations-datasets-track-at-neurips-2026/
- **ED-REFLECT**: https://blog.neurips.cc/2026/12/04/reflections-on-the-neurips-2026-evaluations-datasets-track/
- **MAIN-REFLECT**: https://blog.neurips.cc/2026/12/04/reflections-on-the-neurips-2026-main-track-review-process/
- **CR-1.1**: https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html
- **CR-RAI**: https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html

### Dates, format, checklist

| Requirement | Required/Recommended | Year of source | Source URL |
|---|---|---|---|
| E&D follows the Main Track call for its timeline, requirements, formatting, code of conduct and ethics review. It is reviewed as stringently as the Main Track, and accepted papers appear in the same proceedings. | Required | 2026 | CFP-ED; FAQ |
| Abstract deadline: **4 May 2026 AoE**. Every author needs an OpenReview profile by then. | Required | 2026 | CFP-ED; CFP-MAIN; HB |
| Full paper deadline, **including all supplementary materials**: **6 May 2026 AoE**. There is no separate, later supplementary deadline. | Required | 2026 | CFP-MAIN; CFP-ED |
| For E&D, data and code **are not supplementary material**. If the submission has them, they must be in final form by the full-paper deadline. | Required | 2026 | FAQ |
| A dataset can be changed until the deadline. Afterwards automated checks run, and a change that invalidates the reviews (before camera-ready or proceedings) can lead to removal. | Required | 2026 | FAQ |
| Main text is limited to **9 content pages**, figures and tables included. References, appendices and the mandatory checklist do not count. Camera-ready gets +1 page. | Required | 2026 | HB |
| Reviewers tolerate an overrun of **up to 5 lines**. Altered margins, fonts or page size, or a non-LaTeX submission, are desk-rejection triggers. | Tolerance / Required | 2026 | REV; HB |
| Use the year's official LaTeX style, with no margin or font changes. In 2026 that was `neurips_2026.sty` with option `[eandd]`. | Required | 2026 | FAQ; HB |
| The `[eandd]` option is the same for **both** double- and single-blind submissions. Single-blind is selected in the submission form, not in LaTeX. Non-anonymous preprints use `[preprint]`, not `[final]`. | Required | 2026 | FAQ (Q "LaTeX configuration for single-blind", updated); HB |
| The 2026 style bundle is at media.neurips.cc (`Formatting_Instructions_For_NeurIPS_2026.zip`). On 2026-12-04 the server headers gave HTTP 200, 20,259 bytes, last modified 2026-06-23. Headers only were checked; the file was not downloaded. | Info | 2026 | https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip |
| Submit one PDF of at most 50 MB, ordered paper, references, appendices, then checklist. | Required | 2026 | HB |
| The **Main Track NeurIPS Paper Checklist** (16 questions, in the template) is mandatory. A paper without it "will be desk rejected". "No" or "NA" with a justification is not grounds for rejection. **No separate E&D checklist was found**; the FAQ says E&D uses the main-track template. | Required | 2026 | CHK; HB; FAQ; REV |
| Authors indicate their paper's **primary contribution type**. The E&D types are: Benchmark Design and Benchmark Analysis; Evaluation Methodology and Metrics; Evaluation Tools, Frameworks and Infrastructure; Reproducibility, Auditing and Stress-Testing; Human-Centered Evaluation; Datasets and Data Resources; Dataset Documentation, Auditing and Responsible Data; Data-Centric Methods. | Required (form) | 2026 | REV; ED-REFLECT |
| A paper goes to one track only. It cannot switch track or type after submission, and cannot be submitted to both Main and E&D. Dual submission and thin slicing are prohibited. | Required | 2026 | FAQ; HB |
| All authors need complete OpenReview profiles (publications, affiliations, conflicts). Profiles without an institutional email go through moderation that can take up to 2 weeks. After the abstract deadline only the author order can change. | Required | 2026 | HB |

### Anonymity, preprints, repositories

| Requirement | Required/Recommended | Year of source | Source URL |
|---|---|---|---|
| Review is **double-blind by default**. Single-blind is allowed only for *dataset* submissions where anonymization is impossible for scientific or ethical reasons (for example, collection reveals the institution, or the data sits on a gated institutional platform). Authors choose it in the form. Even under single-blind, no author names may appear in the manuscript. | Required | 2026 | CFP-ED; FAQ |
| Benchmarks that cannot be fully anonymized (for example, ones built on an existing codebase) must make a **best-effort** attempt to anonymize. | Required | 2026 | CFP-ED |
| Nothing identifying may appear in the paper, the supplement or linked material, **code included**. No acknowledgements. Cite your own work in the third person. Authors are responsible for anonymous browsing of every link. Violations are desk-rejected. | Required | 2026 | HB |
| Use **anonymous accounts** on data-hosting platforms and make sure nothing leaks, **including in the Croissant file**. For code, a public GitHub repository can be exposed through an anonymizing service such as anonymous.4open.science. | Required (anonymity); tool suggested | 2026 | FAQ |
| Reviewers are told to flag a non-anonymized tools or methods paper to the AC. 2026 enforcement in E&D: 66 papers flagged for anonymity, 40 desk-rejected. ED-REFLECT says single-blind was applied "with some flexibility" and suggests more systematic checks in future. | Enforcement | 2026 | REV; ED-REFLECT |
| **Non-anonymous preprints** (arXiv, personal sites, social media) do not cause rejection, and anonymized work already on arXiv need not be cited. The public version must not say it is under review at NeurIPS. Aggressive advertising may be treated as a double-blind violation. Reviewers are told not to search for preprints. | Allowed | 2026 | HB; REV |
| A public, attributable code repository may exist. **No official rule forbids it**, but the submission must not point to it: links must be anonymized during review and de-anonymized at camera-ready. | Required | 2026 | HB; FAQ |
| Supplementary material is a single anonymized ZIP of at most 100 MB, and must directly support the paper. For E&D, code and data are **not** part of it; they go through hosting URLs. | Required | 2026 | HB; FAQ |

### Datasets, Croissant, hosting

| Requirement | Required/Recommended | Year of source | Source URL |
|---|---|---|---|
| **Scope of the dataset rules.** Data hosting and Croissant apply only to submissions that introduce **new datasets**. An environment-only benchmark, an audit of public data, or a theoretical framework needs no data hosting, but still follows code hosting. HOST: an "executable environment/codebase rather than a static dataset" needs no dataset hosting. | Rule | 2026 | FAQ; HOST |
| **Synthetic datasets** must meet all the data-hosting guidelines. | Required | 2026 | FAQ |
| Each new dataset needs a **Croissant file**, uploaded with the OpenReview submission. A collection needs one file per dataset, zipped together, with a dataset URL pointing to a page that documents the collection. | Required | 2026 | CFP-ED; HOST; FAQ |
| **Croissant core fields** listed by NeurIPS: `@context`, `@type`=`sc:Dataset`, `name`, `url`, `license`, `conformsTo`, `distribution`, `recordSet`. FileObject: `@id`, `contentUrl`, `encodingFormat`. FileSet: `@id`, `containedIn`, `includes`, `encodingFormat`. RecordSet: `@id` and at least one field. Field: `@id`, `dataType`, and `source` or `value`. | Required | 2026 | HOST |
| The Croissant spec that HOST links is **1.1** (published 2026-01-29; `conformsTo` `http://mlcommons.org/croissant/1.1`). In 1.1 the required dataset properties also include `description`, `creator` and `datePublished`. `sha256` on a FileObject is optional but strongly recommended for versioned datasets. PROV-O provenance is recommended. | Required (spec) | 2026 (spec 1.1) | CR-1.1; HOST |
| If the file type is unsupported, still submit Croissant with dataset-level metadata and FileObject/FileSet entries; RecordSets may be omitted. | Allowed | 2026 | FAQ |
| **RAI metadata is mandatory.** CFP-ED words it as a "request", but HOST, RAI-BLOG and ED-REFLECT call it mandatory. A missing RAI block is flagged and may be grounds for rejection. Empty or placeholder text may be desk-rejected. 2026 enforcement: 42 submissions flagged for missing Croissant, 38 desk-rejected. | Required | 2026 | HOST; RAI-BLOG; REV; ED-REFLECT |
| The **minimal RAI set has 8 fields**: `rai:dataLimitations`, `rai:dataBiases`, `rai:personalSensitiveInformation`, `rai:dataUseCases`, `rai:dataSocialImpact`, `rai:hasSyntheticData` (boolean), `prov:wasDerivedFrom` (source or seed datasets), `prov:wasGeneratedBy` (a `prov:Activity` with a `prov:Agent`/`prov:SoftwareAgent`). The last three are **not** in the 20-property RAI 1.0 vocabulary. | Required | 2026 | HOST; RAI-GUIDE; CR-RAI |
| If `rai:hasSyntheticData` is true, document the seed data, the generator name and version, and its validation (resemblance and utility). If there is no personal data, say so explicitly. | Recommended (guideline) | 2026 | RAI-GUIDE |
| Where Croissant cannot express an RAI item, it may point to a paper section. The main paper must touch on the RAI topics at least briefly. | Allowed / Required | 2026 | HOST; RAI-BLOG |
| **Validation.** Validate with the online Croissant checker (HF Space `JoaquinVanschoren/croissant-checker`), and add RAI fields with the online RAI editor (`.../croissant-rai-checker`). Reviewers see the same automated report: URL access, platform validity, core and RAI presence. The FAQ says the checker **can be run locally** (code from the app's menu, or clone the Space). An invalid file or inaccessible data may be desk-rejected after the window closes. | Required (valid file); tool recommended | 2026 | HOST; FAQ; REV |
| **Preferred hosts** are Harvard Dataverse, Kaggle, Hugging Face and OpenML; they auto-generate core Croissant but not RAI. **Other hosts** (examples given: GitHub, a cloud bucket, **Zenodo**) are allowed if reviewers can reach the data by URL, but the Croissant file must be written by hand. | Preferred / Allowed | 2026 | HOST; CFP-ED |
| Private preview links exist on Dataverse and Kaggle. The DOI column of the HOST table says Dataverse, Kaggle and HF mint DOIs; OpenML does not. | Info | 2026 | HOST; FAQ |
| **Reviewer access at submission.** Data and code must be reachable by all reviewers, ACs and SACs without asking the authors; non-compliance justifies desk rejection. 2026: 17 E&D papers desk-rejected for inaccessible or improperly hosted data or code. Data must be public by camera-ready, or the paper may be removed. | Required | 2026 | CFP-ED; FAQ; ED-REFLECT |
| **Long-term availability.** New datasets must stay available long-term and stay hosted after the conference. | Required | 2026 | CFP-ED; HOST |
| **Main-track best practice for datasets:** a persistent identifier (DOI or Compact Identifier), a long-term preservation repository, Schema.org/DCAT metadata, and the licence or access restrictions described in the paper. Justify any of these you cannot meet. | Recommended | 2026 | HB |
| **Licence.** Use a clear licence; open data licences are recommended. The licence must appear in the Croissant file. | Required (in Croissant); open recommended | 2026 | HOST |
| **Datasheet / data card.** Neither is required by name. Data Cards appear in CFP-ED only as an in-scope research topic. Checklist Q13 requires new assets to be documented, alongside the assets, with structured details (training, licence, limitations, consent). | Q13 required; datasheet not required | 2026 | CHK; CFP-ED |
| **Maintenance plan.** Not explicitly required in 2026 E&D. RAI 1.0 defines an optional `rai:dataReleaseMaintenancePlan`. | Not required | 2026 / RAI 1.0 (2024) | CR-RAI |
| **Existing public datasets** need not be re-hosted. Give source links and executable processing code, and do not claim them as your contribution. If curating them is a key contribution, the hosting rules apply. | Required | 2026 | FAQ |
| A dataset over 4 GB must also provide a smaller sample. Not applicable to RHOB (12 MB). | Required if >4 GB | 2026 | FAQ |

### Code

| Requirement | Required/Recommended | Year of source | Source URL |
|---|---|---|---|
| Code is **required at submission** when the primary contribution is a reusable executable artifact (a benchmark suite, evaluation environment, data generator or software tool). For analytical work it is strongly encouraged. Without code, authors fill a `code_submission_justification` field. | Required / Encouraged | 2026 | CFP-ED; REV |
| Code is provided as a **URL to a hosting platform** (GitHub, Bitbucket and so on), not as supplementary material. It must be documented, executable and anonymized; an anonymization service is acceptable. | Required | 2026 | FAQ; CFP-ED |
| For the Tools/Frameworks type: "No code = reject unless a convincing justification is provided." The documentation must be enough to install, run and extend the tool independently. Reviewers run code in isolated environments (Docker, VM or sandboxed cloud). | Required | 2026 | REV |
| **Main-track guidance on code:** ideally self-contained and executable, with training/evaluation code and dependency specifications; otherwise explain why. | Recommended | 2026 | HB |
| Reproducibility is reviewed per contribution type: could another team re-run the benchmark from the paper; is the method detailed enough to replicate; are audit claims verifiable without the code. | Review criterion | 2026 | REV |
| All code and data must be documented and **public by camera-ready**, with de-anonymized links. | Required | 2026 | CFP-ED; HB |

### LLM use, reviewing obligations, camera-ready

| Requirement | Required/Recommended | Year of source | Source URL |
|---|---|---|---|
| **Authors.** LLMs may be used. Use must be **documented** only if it is an important, original or non-standard part of the method (checklist Q16); spelling, grammar, editing and basic coding help need no disclosure. Authors are fully responsible for all content, including references. LLMs and agents cannot be authors. Prompt injection is prohibited. | Required | 2026 | HB; CHK; ED-REFLECT |
| The 2026 submission form also asked whether LLMs were used to prepare the paper; 28% of submissions left it blank. | Form field | 2026 | ED-REFLECT |
| **Hallucinated citations violate the Code of Conduct.** In 2026 E&D, papers with **two or more confirmed major citation issues were desk-rejected (58 papers)**; authors had 48 hours to supply evidence. | Required | 2026 | HB; ED-REFLECT |
| **Reviewers and ACs.** No LLM or agent use in E&D reviewing, and E&D had no AI-assisted reviewing experiment. NeurIPS embeds a prompt-injection watermark in every submission PDF. A reviewer-author found in violation can have their own papers desk-rejected (8 E&D papers in 2026). | Required (reviewers) | 2026 | REV; ED-REFLECT |
| **Reciprocal reviewing.** Each submission with a *qualified* author must nominate one as a reviewer. Qualified means at least 2 first-author or at least 5 co-authored archival ML publications; workshop papers do not count. Authors with 4 or more E&D submissions are auto-enrolled. Reviewer-authors who review late lose access to their own reviews, and negligent ones risk desk rejection. | Required | 2026 | ED-REFLECT; MAIN-REFLECT; HB |
| **Camera-ready:** a lay summary, a funding statement and a competing-interests disclosure. Reviews of accepted papers become public. | Required | 2026 | HB |
| At least one author must **register and present in person**; a virtual pass is not enough. The 2027 meeting is in Europe. | Required | 2026 | HB; https://neurips.cc/Conferences/FutureMeetings |

### Scope: what an "evaluations" paper must address

| Requirement | Required/Recommended | Year of source | Source URL |
|---|---|---|---|
| State the paper's **evaluative role**: what claims it supports, under what assumptions, and with what limitations. Every reviewer is asked to reflect on these claims. The paper need not propose a model or beat a baseline. | Required (expected) | 2026 | CFP-ED; SCOPE-BLOG; REV |
| A dataset's relationship to the evaluative claims must be clearly stated. Releasing data without the problem setting, evaluation setup and interpretive limits is unlikely to be in scope. | Required (expected) | 2026 | SCOPE-BLOG; REV |
| *Benchmark Design and Analysis* review questions: is task design, item selection and setup rigorous; are saturation and overfitting addressed; could another team re-run it; does it change how progress is measured. | Review criterion | 2026 | REV |
| *Evaluation Methodology and Metrics* review questions: statistical soundness and validity; enough detail to replicate; does applying it to existing benchmarks shift conclusions. A new framing alone can suffice. | Review criterion | 2026 | REV |
| *Reproducibility, Auditing and Stress-Testing* review questions: systematic rather than superficial; a negative result must be deep and carefully controlled; claims verifiable without the code. In 2026 this type had the lowest acceptance rate (21%). | Review criterion | 2026 | REV; ED-REFLECT |
| Negative results are welcome in E&D if they are empirical and thoroughly shown. Purely theoretical negative results belong in the Main Track. | Guidance | 2026 | FAQ |

### Announced or considered for 2027

| Item | Status | Year of source | Source URL |
|---|---|---|---|
| A 2027 E&D call, dates and style file | **Not published** (404) | 2027 (checked 2026-12-04) | https://neurips.cc/Conferences/2027/CallForEvaluationsDatasets |
| The 2027 meeting is in Europe; no city or dates yet | Announced | 2026 | https://neurips.cc/Conferences/FutureMeetings |
| More systematic checks on when single-blind is warranted | Consideration | 2026-12-04 | ED-REFLECT |
| Stricter reciprocal-reviewer nomination | Consideration ("may enforce") | 2026-12-04 | ED-REFLECT |
| Croissant metadata editable directly on hosting platforms | In discussion | 2026-12-04 | ED-REFLECT |
| E&D possibly folded into contribution types in a unified review process, rather than kept as a dedicated track | Consideration | 2026-12-04 | ED-REFLECT |
| Main track: likely primary-author submission limits, plus an initial desk-reject and vetting phase | Expectation, not a rule | 2026-12-04 | MAIN-REFLECT |
| 2027 deadlines of abstract 14 May and paper 21 May (third-party calendar) | **Unconfirmed**, not on any official page | — | not official |

---

## Gap list

A gap list comparing these rules with the paper's own submission notes is kept with the paper source, outside this repository, because the submission is held out of the public repo for double-blind review (commit 9c9c210).

---

## (c) URLs not reached, or reached without usable content

| URL | Result |
|---|---|
| https://neurips.cc/Conferences/2027/CallForEvaluationsDatasets | HTTP 404 (not published) |
| https://neurips.cc/Conferences/2027 | HTTP 404 |
| https://neurips.cc/Conferences/2027/Dates | HTTP 404 |
| https://neurips.cc/Conferences/2026/LLM | HTTP 404. No standalone 2026 LLM-policy page was found; the LLM rules come from HB, CHK and ED-REFLECT. |
| https://openreview.net/group?id=NeurIPS.cc/2026/Evaluations_and_Datasets_Track | Reached, but rendered by JavaScript. Only the venue name was visible; no submission form fields could be read. |
| https://huggingface.co/spaces/JoaquinVanschoren/croissant-checker | Reached, but only the Space shell; no description of the checks. The run-locally guidance comes from the FAQ. |
| https://media.neurips.cc/Conferences/NeurIPS2026/Formatting_Instructions_For_NeurIPS_2026.zip | HTTP headers only (200, 20,259 bytes). **Not downloaded**, because downloads need user permission. The local `neurips_2026.sty` was therefore not diffed against it. |
| Platform appendix Google Doc linked from HOST (`1_bWYjvOJp4Wx5EFJJJ8ploOkoeFkDdR7OtXgNx7hQns`) | Not attempted; it holds per-platform upload instructions only. |
| A Croissant RAI 1.1 spec | Not located. CR-RAI serves RAI 1.0 (2024-03-06). The `hasSyntheticData` and `prov:*` definitions come from the NeurIPS RAI guideline, reached through the Google Docs text export, and from CR-1.1 for PROV-O. |
| Third-party 2027 deadline calendar (opencurious.com) | Not fetched; seen only in a search snippet. Unofficial. |
