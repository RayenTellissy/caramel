BLOOD ?= $(if $(wildcard .local/toolchain/bin/blood),.local/toolchain/bin/blood,blood)
GO ?= $(if $(wildcard .local/go/bin/go),.local/go/bin/go,go)
PYTHON ?= python3
PACKAGES := caramel example service bench/caramel bench/scale cli

.PHONY: run service cli test check examples build smoke verify bench-caramel-build bench-build bench-verify bench report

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

examples:
	mkdir -p bin
	$(BLOOD) build --release example.main -o bin/tasks
	$(BLOOD) build --release serviceapp.main -o bin/service

build: cli examples

smoke: build
	$(PYTHON) service/smoke.py

verify: check test smoke
	BLOOD="$(BLOOD)" $(PYTHON) cli/smoke.py

bench-caramel-build:
	mkdir -p bin
	$(BLOOD) build --release benchapi.main -o bin/bench-caramel
	$(BLOOD) build --release scaleapi.main -o bin/bench-scale
	$(GO) build -o bin/bench-load bench/driver/main.go

bench-build: bench-caramel-build
	$(GO) build -o bin/bench-go bench/go/main.go
	cargo build --locked --release --manifest-path bench/rust/Cargo.toml --target-dir bench/rust/target
	npm --prefix bench/nest ci --ignore-scripts --no-audit --no-fund
	npm --prefix bench/nest run build

bench-verify: bench-build examples
	$(PYTHON) bench/run.py --verify
	$(PYTHON) bench/scale.py --verify

bench: bench-build
	BLOOD="$(BLOOD)" GO="$(GO)" $(PYTHON) bench/run.py
	$(MAKE) report

report:
	$(PYTHON) bench/report.py
