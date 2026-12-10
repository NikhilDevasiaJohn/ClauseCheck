import clausecheck


def test_package_import_and_has_version():
    assert isinstance(clausecheck.__version__, str)
