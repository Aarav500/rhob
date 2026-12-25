# Labelling 31 passages from published papers

Thank you for doing this. You'll read 31 short passages from papers about machine-learning
benchmarks and answer two questions about each one. There's no quota. Any label can be right
for any number of passages, including none or all of them.

**Please don't** look up this project's paper, code or website until you've sent the sheet back, and
please don't ask an AI assistant what the label should be. The point is to get a reading that owes
nothing to ours. If somebody has already told you what we found, tell us, because it matters.

## What to do

1. Open `blind_sheet.csv` in Excel, Google Sheets or anything similar.
2. For each row, open the `link`. It goes to the page named in `where`. Find the `passage`, then read
   around it, and follow it to any table, figure or appendix it leans on.
3. Fill in `support` and `claims_same`. Leave no blanks. Use `notes` for doubts, and for the table or
   section you relied on.
4. Don't change the other columns. Save it as CSV and send it back.

If you're torn, pick the label you'd defend and say why in `notes`. Please don't ask us which one fits.
If a link doesn't open or a passage isn't there, say so in `notes` and tell us.

## Question 1: `support`

What does the source give as backing for the passage? Choose the strongest that applies.

| Label | Use it when |
|---|---|
| `EQUIVALENCE_TEST` | The source ran a test built to show that things are the same within a stated margin, such as two one-sided tests (TOST) |
| `DIFFERENCE_TEST` | The source ran a test for a difference, or compared confidence intervals, and the passage rests on it finding none |
| `DESCRIPTIVE` | The source gives numbers, a plot or a construction that bears on the passage, and no test |
| `NO_SUPPORT` | The passage is stated and nothing in the source backs it |

A test the paper ran for some other statement doesn't count. The passage has to rest on it.

## Question 2: `claims_same`

Does the passage say, or does the paper go on to rely on, two or more things being the same: equal,
balanced, matched, or no better and no worse than each other?

- `yes`: it does.
- `no`: it only reports that no difference was found, or says the evidence doesn't settle it, or it's
  about something else.

## Made-up examples

| Passage | What the source has | `support` | `claims_same` |
|---|---|---|---|
| "The two groups are matched on age (p = 0.41)." | A t-test | `DIFFERENCE_TEST` | `yes` |
| "We saw no significant change, but with four runs we can't rule one out." | A t-test | `DIFFERENCE_TEST` | `no` |
| "Splits A and B are equally hard." | Mean scores of 71.2 and 71.5 in a table | `DESCRIPTIVE` | `yes` |
| "Our prompts are unbiased." | Nothing more | `NO_SUPPORT` | `no` |
| "Raters agree with the tool to within 2 points (TOST, p = 0.01)." | Two one-sided tests | `EQUIVALENCE_TEST` | `yes` |
