# Contributing

Thank you for taking an interest in OpenPost.

1. Open an issue describing the editing workflow, expected behavior, and reproducible steps.
2. Do not include private footage, client names, personal information, or sensitive paths. Synthetic media is preferred.
3. Create a branch from the default branch and use clear, focused commits.
4. Run `python3 -m unittest discover -v` before opening a pull request.
5. Add or update tests when changing behavior, and document any limitations.

Keep all operations non-destructive by default. New features must avoid unexpected modification, deletion, or cloud upload of source media. Generated binaries, media and credentials should not be committed.

By contributing, you agree to license your contributions under the project's MIT license. Be respectful of other contributors and describe AI-assisted contributions honestly when relevant.
