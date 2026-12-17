# DisasterGuard AI - Runtime Dependency Audit

import ast
import sys
from pathlib import Path
from importlib import metadata


BASE_DIR = Path(__file__).resolve().parents[1]

SCAN_DIRECTORIES = [
    BASE_DIR / "backend",
    BASE_DIR / "models"
]

LOCAL_MODULES = {
    "backend",
    "models",
    "scripts",
    "tests"
}

STANDARD_MODULES = set(sys.stdlib_module_names)

package_mapping = metadata.packages_distributions()

imports = {}
syntax_errors = []


def scan_file(file_path):

    try:

        source = file_path.read_text(
            encoding="utf-8"
        )

        tree = ast.parse(source)

    except Exception as error:

        syntax_errors.append(
            (str(file_path), str(error))
        )

        return

    for node in ast.walk(tree):

        modules = []

        if isinstance(node, ast.Import):

            modules = [
                alias.name.split(".")[0]
                for alias in node.names
            ]

        elif isinstance(node, ast.ImportFrom):

            if node.level == 0 and node.module:

                modules = [
                    node.module.split(".")[0]
                ]

        for module in modules:

            if module in STANDARD_MODULES:
                continue

            if module in LOCAL_MODULES:
                continue

            imports.setdefault(
                module, set()
            ).add(
                str(file_path.relative_to(BASE_DIR))
            )


print("=" * 65)
print("DISASTERGUARD AI - DEPENDENCY AUDIT")
print("=" * 65)

print(f"\nPython: {sys.version.split()[0]}")

file_count = 0

for directory in SCAN_DIRECTORIES:

    for file_path in directory.rglob("*.py"):

        if "__pycache__" in file_path.parts:
            continue

        scan_file(file_path)

        file_count += 1


print(f"Python files scanned: {file_count}")

print("\n" + "=" * 65)
print("EXTERNAL IMPORTS")
print("=" * 65)

dependencies = set()
unresolved = []

for module in sorted(imports):

    distributions = package_mapping.get(
        module, []
    )

    print(f"\nModule: {module}")

    if not distributions:

        print("  Distribution: Unresolved")

        unresolved.append(module)

    else:

        for distribution in distributions:

            try:

                version = metadata.version(
                    distribution
                )

                dependency = (
                    f"{distribution}=={version}"
                )

                dependencies.add(dependency)

                print(f"  Package: {dependency}")

            except metadata.PackageNotFoundError:

                print(
                    f"  Package not found: "
                    f"{distribution}"
                )

    print("  Used in:")

    for file_name in sorted(imports[module]):

        print(f"    - {file_name}")


print("\n" + "=" * 65)
print("DETECTED DEPENDENCIES")
print("=" * 65)

for dependency in sorted(
    dependencies,
    key=str.lower
):

    print(dependency)


print("\n" + "=" * 65)
print("IMPORTANT RUNTIME PACKAGES")
print("=" * 65)

important_packages = [

    "fastapi",
    "uvicorn",
    "pydantic",
    "numpy",
    "pandas",
    "scikit-learn",
    "scipy",
    "xgboost",
    "joblib",
    "requests",
    "httpx",
    "python-dotenv",
    "sentence-transformers",
    "transformers",
    "tokenizers",
    "torch",
    "faiss-cpu",
    "PyMuPDF",
    "google-genai",
    "APScheduler",
    "shapely",
    "twilio",
    "certifi",
    "tzdata"

]

for package in important_packages:

    try:

        version = metadata.version(package)

        print(f"{package}=={version}")

    except metadata.PackageNotFoundError:

        print(f"{package}: NOT INSTALLED")


print("\n" + "=" * 65)
print("AUDIT SUMMARY")
print("=" * 65)

print(f"Files scanned: {file_count}")

print(
    f"External modules: {len(imports)}"
)

print(
    f"Detected packages: {len(dependencies)}"
)

print(
    f"Unresolved modules: {len(unresolved)}"
)

for module in unresolved:

    print(f"  - {module}")

print(
    f"Syntax errors: {len(syntax_errors)}"
)

for file_name, error in syntax_errors:

    print(f"  - {file_name}: {error}")

print("\nDependency audit completed.")