PYTHON ?= $(shell command -v python3.12 || echo /usr/bin/python3)

.PHONY: setup test run cluster image deploy ui destroy

setup:
	$(PYTHON) -m venv .venv && .venv/bin/pip install -r requirements-dev.txt

test:
	.venv/bin/python -m pytest -q

run:
	.venv/bin/python run_local.py

cluster:
	kind create cluster --name electricity

image:
	docker build -t electricity-airflow:local .
	kind load docker-image electricity-airflow:local --name electricity

deploy:
	terraform -chdir=terraform init
	terraform -chdir=terraform apply

ui:
	kubectl -n data-platform port-forward svc/airflow-api-server 8080:8080

destroy:
	kind delete cluster --name electricity
	rm -f terraform/terraform.tfstate*
