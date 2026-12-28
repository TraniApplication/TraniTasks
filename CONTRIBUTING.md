# Contributing to TraniTasks

1. Open an issue describing the bug or idea. For bugs, include your Windows and Python versions,
   the steps to reproduce and the relevant lines of `errors.log` or `build.log`
   (remove personal information first). Never attach your database or passwords.
2. Create a branch from `main`.
3. Keep changes focused and add or update tests.
4. Run `python -m unittest -v tests.test_app` on Windows.
5. Open a pull request explaining what changed and why.

## Translations
All interface text lives in `app/i18n.py`. Every new key needs Portuguese, English and Spanish.
