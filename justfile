default:
    @just --list

check:
    blood check
    blood lint

test: build
    blood test
    python3 tests/e2e.py ./switcher

build:
    blood build switcher.main --release -o ./switcher

# Builds the copy that Ghostty runs. The link sits outside the repo because Blood
# refuses to load a package that holds one.
install:
    nix build --out-link ../result
