BLOOD ?= $(if $(wildcard .local/toolchain/bin/blood),.local/toolchain/bin/blood,blood)
GO ?= $(if $(wildcard .local/go/bin/go),.local/go/bin/go,go)
PYTHON ?= python3
PACKAGES := caramel example service bench/caramel cli

.PHONY: run service cli test check build smoke verify bench-build bench-verify bench report

run:
	$(BLOOD) run example.main

service:
	$(BLOOD) run serviceapp.main

test:
	$(BLOOD) test

check:
	$(BLOOD) check
	$(BLOOD) lint $(PACKAGES)

cli:
	mkdir -p bin
	$(BLOOD) build --release caramelcli.main -o bin/caramel

build: cli
	mkdir -p bin
	$(BLOOD) build --release example.main -o bin/tasks
	$(BLOOD) build --release serviceapp.main -o bin/service

smoke: build
	$(PYTHON) service/smoke.py

verify: check test smoke
	BLOOD="$(BLOOD)" $(PYTHON) cli/smoke.py

bench-build:
	mkdir -p bin
	$(BLOOD) build --release benchapi.main -o bin/bench-caramel
	$(GO) build -o bin/bench-go bench/go/main.go
	$(GO) build -o bin/bench-load bench/driver/main.go
	cargo build --locked --release --manifest-path bench/rust/Cargo.toml --target-dir bench/rust/target
	npm --prefix bench/nest ci --ignore-scripts --no-audit --no-fund
	npm --prefix bench/nest run build

bench-verify: bench-build
	$(PYTHON) bench/run.py --verify

bench: bench-build
	BLOOD="$(BLOOD)" GO="$(GO)" $(PYTHON) bench/run.py
	$(MAKE) report

report:
	$(PYTHON) bench/report.py
