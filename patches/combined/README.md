# Combined port changes

`recompose-port-changes.patch` is the full set of changes the Mac port makes to
the Recompose toolkit, taken against Recompose commit **9886402**. It covers
all of the individual patches in `patches/`, plus later changes that the
numbered patches don't carry (including uncommitted work in the port's local
Recompose copy).

`changed-files.txt` lists every file it adds or modifies.

Apply it to a fresh Recompose clone:

```bash
git clone https://github.com/Joshspeakman/recompose.git recompose
git -C recompose checkout 9886402
git -C recompose apply ../patches/combined/recompose-port-changes.patch
```

Then add the Cat in the Hat title project from `title/catinthehat/` (see
`BUILDING.md`).
