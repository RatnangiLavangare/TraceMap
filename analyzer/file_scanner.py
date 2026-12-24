
import ast


def scan_python_file(file_content):
    try:
        source_code = file_content.decode("utf-8")
        tree = ast.parse(source_code)

        functions = []
        imports = []

        for node in ast.walk(tree):

            if isinstance(node, ast.FunctionDef):
                functions.append(node.name)

            elif isinstance(node, ast.Import):
                for item in node.names:
                    imports.append(item.name)

            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)

        return {
            "functions": functions,
            "imports": imports,
            "total_functions": len(functions),
            "total_imports": len(imports),
            "status": "Success"
        }

    except Exception as error:
        return {
            "functions": [],
            "imports": [],
            "total_functions": 0,
            "total_imports": 0,
            "status": "Error",
            "message": str(error)
        }
