#!/usr/bin/env bash
# Run MedSimplify — activates the virtualenv automatically
set -e
cd "$(dirname "$0")"
source env/bin/activate
exec streamlit run app.py "$@"
