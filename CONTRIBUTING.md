# Contributing

Use Python 3.12 or newer. From the checkout run the following commands.

```sh
python -m unittest discover -s tests
python -m pinbrief check
python -m pinbrief --root examples/release check
python tools/audit.py
```

If a check changes, inspect the referenced code and the note. Explain why any reviewed pin changed in your pull request. A focused failing example and regression test are more useful than a new integration without a use case. Do not refresh unrelated notes. Keep fixtures synthetic. Contributions are offered under MIT.

The project uses its own manifest. Start with `python -m pinbrief brief --scope main`. A partial result exits 1. Never treat a generated note as authorization.

Runtime uses Python's standard library. Building a wheel uses [setuptools](https://github.com/pypa/setuptools) (MIT, build only). The optional CI workflow calls [checkout](https://github.com/actions/checkout) and [setup-python](https://github.com/actions/setup-python) on GitHub runners. Neither is shipped in the wheel. No model files, provider SDKs, private data or third-party project sources are required. Before adding dependencies record their version, origin, license, redistribution notices and security impact.
