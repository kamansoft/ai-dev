# projects-dev-notes

One folder per wired project (the repository folder name), created by `install.sh`. Everything here except this README is
git-ignored: it is the projects' history, not part of the toolkit.

```text
<project>/
├── PROJECT-OVERVIEW.md      optional, human-owned
├── local-dev/               tool state (project.env is class C; env/, tmp/, logs/, backup/ are class A, never opened by agents)
└── <STORY-ID>/              one folder per story (layout in ../AGENTS.md)
```
