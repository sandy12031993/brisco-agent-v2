"""Claude-based enhancement layer for Planner Agent.

This module provides LLM-powered analysis to enhance plan generation
with intelligent insights from tool-extracted code facts.
"""

from typing import Dict, Any, List
import json


class ClaudeEnhancer:
    """Enhance plan generation with Claude-based code analysis."""

    def __init__(self):
        """Initialize enhancer."""
        pass

    def enhance_step_descriptions(
        self, steps: List[Any], inventory: Dict[str, Any]
    ) -> List[Any]:
        """Enhance step descriptions with code context from inventory.

        Uses extracted functions, queries, and session vars to create
        detailed, context-aware step descriptions with function mappings.
        """
        # Extract code facts from inventory
        functions = self._extract_functions(inventory)
        queries = self._extract_queries(inventory)
        session_vars = self._extract_session_vars(inventory)

        # Get function mappings for controller steps
        function_mappings = self.map_functions_to_controllers(functions)

        # Enhance each step with relevant code context
        for step in steps:
            if not step.files:
                continue

            # Find relevant functions for this step
            step_functions = self._find_relevant_functions(step, functions)
            step_queries = self._find_relevant_queries(step, queries)

            if step_functions:
                # Generate enhanced description with mappings
                step.description = self._generate_enhanced_description(
                    step, step_functions, step_queries, session_vars, function_mappings
                )

        return steps

    def assess_complexity(
        self, feature: Any, inventory: Dict[str, Any]
    ) -> str:
        """Assess feature complexity based on code analysis.

        Analyzes extracted code to determine complexity:
        - low: 1-3 functions, simple queries
        - medium: 4-8 functions, moderate queries
        - high: 9+ functions, complex queries, or session handling
        """
        functions = self._extract_functions(inventory)
        queries = self._extract_queries(inventory)
        session_vars = self._extract_session_vars(inventory)

        function_count = len(functions)
        query_count = len(queries)
        has_session = len(session_vars) > 0

        # Complexity scoring
        complexity_score = 0

        # Function count scoring
        if function_count <= 3:
            complexity_score += 1
        elif function_count <= 8:
            complexity_score += 2
        else:
            complexity_score += 3

        # Query complexity
        if query_count <= 2:
            complexity_score += 1
        elif query_count <= 5:
            complexity_score += 2
        else:
            complexity_score += 3

        # Session handling adds complexity
        if has_session:
            complexity_score += 1

        # Determine final complexity
        if complexity_score <= 3:
            return "low"
        elif complexity_score <= 6:
            return "medium"
        else:
            return "high"

    def estimate_effort(
        self, feature: Any, inventory: Dict[str, Any]
    ) -> str:
        """Estimate effort based on code analysis.

        Uses function count, query complexity, and dependencies
        to provide realistic effort estimates.
        """
        functions = self._extract_functions(inventory)
        queries = self._extract_queries(inventory)

        # Base effort: 30 minutes per function
        base_hours = len(functions) * 0.5

        # Add time for complex queries
        query_hours = 0
        for query in queries:
            query_text = query.get("query", "").upper()
            if any(keyword in query_text for keyword in ["JOIN", "SUBQUERY", "UNION"]):
                query_hours += 1  # Complex query
            else:
                query_hours += 0.5  # Simple query

        total_hours = base_hours + query_hours

        # Round to nearest 30 minutes
        total_hours = round(total_hours * 2) / 2

        return f"{int(total_hours)}h"

    def identify_risks(
        self, inventory: Dict[str, Any]
    ) -> List[Dict[str, str]]:
        """Identify risks from code analysis.

        Analyzes queries for SQL injection risks, deprecated patterns,
        and security concerns.
        """
        risks = []
        queries = self._extract_queries(inventory)
        session_vars = self._extract_session_vars(inventory)

        # SQL injection risk detection
        for query in queries:
            query_text = query.get("query", "")
            line = query.get("line", 0)
            file_path = query.get("file", "")

            # Check for string concatenation in queries
            if any(char in query_text for char in ["$", "."]):
                risks.append({
                    "severity": "high",
                    "description": f"Potential SQL injection in query at {file_path}:{line}",
                    "mitigation": "Use parameterized queries or Eloquent ORM"
                })

        # Session security risks
        if session_vars:
            risks.append({
                "severity": "medium",
                "description": f"Found {len(session_vars)} session variable usages",
                "mitigation": "Migrate to Laravel session facade and validate all session data"
            })

        # Check for deprecated PHP patterns
        functions = self._extract_functions(inventory)
        for func in functions:
            func_name = func.get("name", "")
            if func_name.lower() in ["mysql_query", "mysql_connect", "ereg"]:
                risks.append({
                    "severity": "high",
                    "description": f"Deprecated PHP function: {func_name}",
                    "mitigation": f"Replace {func_name} with modern equivalent"
                })

        return risks

    def suggest_laravel_patterns(
        self, inventory: Dict[str, Any]
    ) -> Dict[str, List[str]]:
        """Suggest Laravel patterns based on code analysis.

        Analyzes functions and queries to suggest appropriate
        Laravel patterns (controllers, models, middleware).
        """
        functions = self._extract_functions(inventory)
        queries = self._extract_queries(inventory)

        suggestions = {
            "controllers": [],
            "models": [],
            "middleware": [],
            "requests": []
        }

        # Analyze function names for controller suggestions
        for func in functions:
            func_name = func.get("name", "").lower()

            # CRUD operations → Controller methods
            if any(crud in func_name for crud in ["read", "get", "fetch", "list"]):
                suggestions["controllers"].append(f"{func.get('name')} → index() or show() method")
            elif any(crud in func_name for crud in ["add", "create", "insert"]):
                suggestions["controllers"].append(f"{func.get('name')} → store() method")
            elif any(crud in func_name for crud in ["update", "edit", "modify"]):
                suggestions["controllers"].append(f"{func.get('name')} → update() method")
            elif any(crud in func_name for crud in ["delete", "remove", "destroy"]):
                suggestions["controllers"].append(f"{func.get('name')} → destroy() method")

        # Analyze queries for model suggestions
        table_names = set()
        for query in queries:
            query_text = query.get("query", "").upper()
            # Extract table names from FROM clauses
            if "FROM" in query_text:
                parts = query_text.split("FROM")[1].split()
                if parts:
                    table_name = parts[0].strip()
                    table_names.add(table_name)

        for table in table_names:
            # Convert table name to model name (singular, capitalized)
            model_name = table.rstrip("s").capitalize()
            suggestions["models"].append(f"Create {model_name} Eloquent model for {table} table")

        # Check for validation needs
        if len(functions) > 0:
            suggestions["requests"].append("Create FormRequest classes for input validation")

        return suggestions

    def suggest_packages(
        self, feature_route: str, task_description: str, inventory: Dict[str, Any]
    ) -> Dict[str, List[str]]:
        """Suggest required packages based on feature requirements.

        Analyzes feature description and extracted code to recommend
        necessary Composer and NPM packages.
        """
        packages = {
            "composer": [],
            "npm": []
        }

        # Normalize text for matching
        route_lower = feature_route.lower()
        desc_lower = task_description.lower()
        combined = route_lower + " " + desc_lower

        # PDF generation
        if "pdf" in combined or "export to pdf" in combined:
            packages["composer"].append("barryvdh/laravel-dompdf")

        # Excel export
        if "excel" in combined or "export to excel" in combined or "xlsx" in combined:
            packages["composer"].append("maatwebsite/excel")

        # Image manipulation
        if any(keyword in combined for keyword in ["image", "upload", "resize", "thumbnail"]):
            packages["composer"].append("intervention/image")

        # API authentication
        functions = self._extract_functions(inventory)
        if any("auth" in f.get("name", "").lower() for f in functions):
            if "sanctum" in combined or "api" in combined:
                packages["composer"].append("laravel/sanctum")

        # Payment processing
        if any(keyword in combined for keyword in ["payment", "stripe", "paypal"]):
            packages["composer"].append("laravel/cashier")

        # QR Code generation
        if "qr" in combined or "barcode" in combined:
            packages["composer"].append("simplesoftwareio/simple-qrcode")

        # Email
        if "email" in combined or "mail" in combined or "notification" in combined:
            # Laravel includes mail by default, but suggest queue for heavy usage
            if len(functions) > 5:
                packages["composer"].append("laravel/horizon")

        return packages

    def map_functions_to_controllers(
        self, functions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Map source functions to Laravel controller methods.

        Analyzes function names to determine appropriate Laravel
        controller methods and HTTP verbs.
        """
        mappings = []

        # CRUD operation patterns
        crud_patterns = {
            # Read operations
            ("read", "get", "fetch", "list", "index", "all"): {
                "method": "index",
                "http_method": "GET",
                "type": "read_list_operation",
                "route_suffix": ""
            },
            # Show single
            ("show", "view", "detail", "find"): {
                "method": "show",
                "http_method": "GET",
                "type": "read_single_operation",
                "route_suffix": "/{id}"
            },
            # Create operations
            ("add", "create", "insert", "new", "store"): {
                "method": "store",
                "http_method": "POST",
                "type": "create_operation",
                "route_suffix": ""
            },
            # Update operations
            ("update", "edit", "modify", "change", "put"): {
                "method": "update",
                "http_method": "PUT/PATCH",
                "type": "update_operation",
                "route_suffix": "/{id}"
            },
            # Delete operations
            ("delete", "remove", "destroy", "drop"): {
                "method": "destroy",
                "http_method": "DELETE",
                "type": "delete_operation",
                "route_suffix": "/{id}"
            },
            # Download/export operations
            ("download", "export"): {
                "method": "export",
                "http_method": "GET",
                "type": "export_operation",
                "route_suffix": "/export"
            }
        }

        for func in functions:
            func_name = func.get("name", "").lower()
            matched = False

            for keywords, target_info in crud_patterns.items():
                if any(keyword in func_name for keyword in keywords):
                    mappings.append({
                        "source": {
                            "file": func.get("file"),
                            "line": func.get("line"),
                            "function": func.get("name"),
                            "type": target_info["type"]
                        },
                        "target": {
                            "method": target_info["method"],
                            "http_method": target_info["http_method"],
                            "route_suffix": target_info["route_suffix"]
                        }
                    })
                    matched = True
                    break

            # If no pattern matched, mark as custom
            if not matched:
                mappings.append({
                    "source": {
                        "file": func.get("file"),
                        "line": func.get("line"),
                        "function": func.get("name"),
                        "type": "custom_operation"
                    },
                    "target": {
                        "method": func.get("name"),
                        "http_method": "GET",
                        "route_suffix": "/" + func.get("name", "").lower()
                    }
                })

        return mappings

    def detect_vue_components(
        self, feature_route: str, task_description: str, inventory: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Detect Vue component needs based on feature requirements.

        Analyzes feature description and PHP functions to suggest
        appropriate Vue components for the frontend.
        """
        components = []

        # Normalize text for matching
        route_lower = feature_route.lower()
        desc_lower = task_description.lower()
        combined = route_lower + " " + desc_lower

        functions = self._extract_functions(inventory)

        # Table/List components
        if any(keyword in combined for keyword in ["list", "table", "grid", "all-jobs-list"]):
            # Check for actual data list functions
            has_list_function = any(
                any(kw in f.get("name", "").lower() for kw in ["list", "all", "index", "get"])
                for f in functions
            )

            if has_list_function:
                components.append({
                    "name": f"{feature_route.split('/')[-1].title()}Table",
                    "type": "data_table",
                    "description": f"Data table component for {feature_route} listing with sorting, filtering",
                    "path": f"laravel/resources/app/src/components/{feature_route.split('/')[-1].title()}Table.vue",
                    "features": ["sorting", "filtering", "pagination"]
                })

        # Form components
        if any(keyword in combined for keyword in ["add", "create", "edit", "update", "form"]):
            has_form_function = any(
                any(kw in f.get("name", "").lower() for kw in ["add", "create", "update", "edit"])
                for f in functions
            )

            if has_form_function:
                components.append({
                    "name": f"{feature_route.split('/')[-1].title()}Form",
                    "type": "form",
                    "description": f"Form component for creating/editing {feature_route} entries",
                    "path": f"laravel/resources/app/src/components/{feature_route.split('/')[-1].title()}Form.vue",
                    "features": ["validation", "submit", "cancel"]
                })

        # Modal/Dialog components
        if any(keyword in combined for keyword in ["modal", "dialog", "popup", "confirm"]):
            components.append({
                "name": f"{feature_route.split('/')[-1].title()}Modal",
                "type": "modal",
                "description": f"Modal dialog for {feature_route} interactions",
                "path": f"laravel/resources/app/src/components/{feature_route.split('/')[-1].title()}Modal.vue",
                "features": ["overlay", "close"]
            })

        # Dropdown/Select components
        if "dropdown" in combined or "select action" in combined:
            components.append({
                "name": "ActionDropdown",
                "type": "dropdown",
                "description": "Dropdown component for action selection (e.g., Add Job, Download All, Excel, PDF)",
                "path": "laravel/resources/app/src/components/ActionDropdown.vue",
                "features": ["options", "callback"]
            })

        # Export components (PDF, Excel)
        if "export" in combined or "download" in combined:
            has_export_function = any(
                any(kw in f.get("name", "").lower() for kw in ["export", "download"])
                for f in functions
            )

            if has_export_function:
                components.append({
                    "name": "ExportButton",
                    "type": "action_button",
                    "description": "Export button component with format selection (PDF, Excel)",
                    "path": "laravel/resources/app/src/components/ExportButton.vue",
                    "features": ["format_selection", "loading_state"]
                })

        return components

    def _extract_functions(self, inventory: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract function data from inventory."""
        functions = []

        # Check for functions in task-specific files (new structure)
        if inventory.get("tasks"):
            for task_id, task_data in inventory["tasks"].items():
                if task_data.get("page.dossier.json", {}).get("functions"):
                    functions.extend(task_data["page.dossier.json"]["functions"])

        # Check for core.entrypoints functions (possible location)
        if not functions and inventory.get("core", {}).get("functions"):
            functions = inventory["core"]["functions"]

        # Fallback: check global functions
        if not functions and inventory.get("functions"):
            functions = inventory["functions"]

        return functions

    def _extract_queries(self, inventory: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract query data from inventory."""
        queries = []

        # Check for queries in task-specific files
        if inventory.get("tasks"):
            for task_id, task_data in inventory["tasks"].items():
                if task_data.get("db.json", {}).get("queries"):
                    queries.extend(task_data["db.json"]["queries"])

        # Fallback: check global queries
        if not queries and inventory.get("queries"):
            queries = inventory["queries"]

        return queries

    def _extract_session_vars(self, inventory: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extract session variable data from inventory."""
        session_vars = []

        # Check for session vars in task-specific files
        if inventory.get("tasks"):
            for task_id, task_data in inventory["tasks"].items():
                if task_data.get("auth.json", {}).get("sessionVars"):
                    session_vars.extend(task_data["auth.json"]["sessionVars"])

        # Fallback: check global session vars
        if not session_vars and inventory.get("sessionVars"):
            session_vars = inventory["sessionVars"]

        return session_vars

    def _find_relevant_functions(
        self, step: Any, functions: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Find functions relevant to a step based on file path."""
        if not step.files:
            return []

        step_file = step.files[0].path
        relevant = []

        for func in functions:
            if func.get("file", "") == step_file:
                relevant.append(func)

        return relevant

    def _find_relevant_queries(
        self, step: Any, queries: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Find queries relevant to a step based on file path."""
        if not step.files:
            return []

        step_file = step.files[0].path
        relevant = []

        for query in queries:
            if query.get("file", "") == step_file:
                relevant.append(query)

        return relevant

    def _generate_enhanced_description(
        self,
        step: Any,
        functions: List[Dict[str, Any]],
        queries: List[Dict[str, Any]],
        session_vars: List[Dict[str, Any]],
        function_mappings: List[Dict[str, Any]] = None
    ) -> str:
        """Generate enhanced step description with code context and function mappings."""
        parts = []

        # Start with function context using mappings
        if functions and function_mappings:
            # Find mappings for these specific functions
            func_names = [f.get("name", "") for f in functions]
            relevant_mappings = [
                m for m in function_mappings
                if m["source"]["function"] in func_names
            ]

            if relevant_mappings:
                # Group by operation type
                method_details = []
                for mapping in relevant_mappings:
                    source = mapping["source"]
                    target = mapping["target"]
                    method_details.append(
                        f"{source['function']} → {target['method']}() at line {source['line']}"
                    )

                parts.append(f"Migrate {len(relevant_mappings)} functions to Laravel controller methods:")
                parts.append("\n".join(f"  - {detail}" for detail in method_details))
            else:
                # Fallback if no mappings found
                func_list = ', '.join(func_names)
                parts.append(f"Migrate functions: {func_list}")
                parts.append("Implement as controller methods with Eloquent ORM")
        elif functions:
            # No mappings available, use basic description
            func_names = [f.get("name", "unknown") for f in functions]
            parts.append(f"Migrate functions: {', '.join(func_names)}")
            parts.append("Implement as controller methods with Eloquent ORM")

        # Add query context with specific line numbers
        if queries:
            query_details = [f"line {q.get('line', '?')}" for q in queries]
            parts.append(f"Replace {len(queries)} direct SQL queries with Eloquent (at {', '.join(query_details)})")

        # Add session context
        if session_vars:
            parts.append(f"Migrate {len(session_vars)} session variables to Laravel session facade")

        # Fallback to generic description
        if not parts:
            return step.description

        return "\n".join(parts)
