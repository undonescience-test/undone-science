# Resolution drafts

Not part of the verification circuit. These are drafts of what GOVERNANCE.md
("Resolving a problem") requires before a *verified* problem can move to
*resolved*: `SOLUTION.md`, the Zenodo deposit metadata, and the notices to
beneficiaries.

They are prepared ahead of time, before the three seed solutions are even
submitted to `undone-science`, because the solutions already exist on the
`seed-solutions` branch and the content does not depend on the pull request
number or the DOI, both still unknown. Each file says where those two pending
values go.

When a problem is actually verified there:

1. Copy `<id>/SOLUTION.md` to `problems/<id>/SOLUTION.md`, fill in the pull
   request number and verification date.
2. Create the Zenodo deposit for the release that contains it (connect the
   repository to Zenodo, or upload manually), using `<id>/zenodo-metadata.json`
   as the deposit's metadata; a repository-wide `.zenodo.json`/`CITATION.cff`
   do not fit here because each seed is its own citable work with its own
   authors and title. Fill the DOI into `problem.yaml`'s
   `verification.doi`.
3. Send the notice in `<id>/notice.md` to the beneficiary's `public_channel`
   (and anywhere else relevant), and link it from `verification.notices`.
4. Open the pull request that adds `SOLUTION.md` and the `verification` block;
   once merged, the status workflow can move the problem to `resolved`.

Delete each subdirectory here once its problem is resolved.
