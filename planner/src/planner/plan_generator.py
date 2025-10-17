"""Plan generation logic for Task Planner Agent."""

from typing import Dict, Any, List
from .config import Config
from .models import Plan, Step, Feature, Meta, File, Dependencies, Packages, Risk, Testing
from .io import InputReader
from .normalize import norm_priority, norm_risk
from .claude_enhancer import ClaudeEnhancer


class PlanGenerator:
    """Generate migration plans from analysis inputs."""

    def __init__(self, config: Config):
        self.config = config
        self.reader = InputReader(config)
        self.enhancer = ClaudeEnhancer()

    def generate(
        self, job_id: str, task_id: str, feature_route: str, analysis_job_id: str = None
    ) -> Plan:
        """Generate plan from analysis outputs."""
        # Use same job_id for analysis if not specified
        if analysis_job_id is None:
            analysis_job_id = job_id

        # Load analysis inputs
        inventory = self.reader.read_inventory(analysis_job_id)
        hints = self.reader.read_hints(analysis_job_id, task_id)
        refs = self.reader.read_refs(analysis_job_id, task_id)

        # Load task-specific scratch data (functions, queries, etc) for Claude enhancement
        task_scratch = self.reader.read_task_scratch(analysis_job_id, task_id)

        # Merge scratch data into inventory for enhancer to use
        enhanced_inventory = inventory.copy()
        enhanced_inventory["tasks"] = {task_id: task_scratch}

        # Extract feature information with Claude enhancement
        feature = self._extract_feature(feature_route, hints, refs, enhanced_inventory)

        # Generate steps from hints and refs with enhanced inventory
        steps = self._generate_steps(hints, refs, enhanced_inventory)

        # Extract dependencies with Claude package suggestions
        dependencies = self._extract_dependencies(hints, enhanced_inventory, feature_route, feature.description)

        # Identify risks with Claude enhancement
        risks = self._identify_risks(hints, enhanced_inventory)

        # Generate testing strategy
        testing = self._generate_testing(hints, refs)

        # Create plan
        meta = Meta(
            jobId=job_id,
            taskId=task_id,
            analysisJobId=analysis_job_id,
        )

        plan = Plan(
            meta=meta,
            feature=feature,
            steps=steps,
            dependencies=dependencies,
            risks=risks,
            testing=testing,
        )

        return plan

    def _extract_feature(
        self, route: str, hints: Dict[str, Any], refs: Dict[str, Any], inventory: Dict[str, Any]
    ) -> Feature:
        """Extract feature metadata with coverage computation."""
        # Try to get feature name from hints or use route
        feature_name = hints.get("feature", {}).get("name", route.split("/")[-1].title())

        # Get description from hints or refs
        description = hints.get("feature", {}).get("description", "")
        if not description and refs.get("summary"):
            description = refs.get("summary", "")

        # Use Claude enhancer for complexity assessment based on tool-extracted data
        complexity = self.enhancer.assess_complexity(None, inventory)

        # Use Claude enhancer for effort estimation based on code analysis
        effort = self.enhancer.estimate_effort(None, inventory)

        return Feature(
            name=feature_name,
            route=route,
            description=description or f"Migration of {route} feature",
            complexity=complexity,
            estimatedEffort=effort,
        )

    def _compute_coverage(
        self, steps: List[Step], inventory: Dict[str, Any], feature_route: str
    ) -> int:
        """Compute coverage percentage: mapped files / total candidate files."""
        # Count total candidate legacy files for the feature
        total = 0
        if inventory.get("files"):
            for file_entry in inventory["files"]:
                if feature_route.strip("/") in file_entry.get("path", ""):
                    total += 1

        # Count mapped steps (steps that reference those files)
        mapped_files = set()
        for step in steps:
            if step.files:
                for file in step.files:
                    if feature_route.strip("/") in file.path:
                        mapped_files.add(file.path)

        mapped = len(mapped_files)
        percent = round(mapped / max(1, total) * 100)
        return percent

    def _generate_steps(
        self, hints: Dict[str, Any], refs: Dict[str, Any], inventory: Dict[str, Any]
    ) -> List[Step]:
        """Generate implementation steps using three-signal strategy."""
        steps = []
        step_counter = 1
        seen_steps = set()  # For deduplication: (category, action, file, target_file)

        # Signal 1: Path match from inventory
        feature_route = refs.get("feature", {}).get("route", "")
        if feature_route and inventory.get("files"):
            for file_entry in inventory["files"]:
                file_path = file_entry.get("path", "")
                if feature_route.strip("/") in file_path:
                    category = self._categorize_file(file_path, file_entry.get("type", ""))
                    action = "migrate"
                    step_key = (category, action, file_path, "")

                    if step_key not in seen_steps:
                        step = self._create_step_from_path(
                            file_path, file_entry.get("type", ""), step_counter
                        )
                        if step:
                            steps.append(step)
                            seen_steps.add(step_key)
                            step_counter += 1

        # Signal 2: Mapping hints (legacy → Laravel/Vue targets)
        if hints.get("recommendations"):
            for rec in hints["recommendations"]:
                step, step_key = self._create_step_from_hint(rec, step_counter)
                if step and step_key not in seen_steps:
                    steps.append(step)
                    seen_steps.add(step_key)
                    step_counter += 1

        # Signal 3: Refs (controllers, routes, policies, Vue routes/views)
        if refs.get("controllers"):
            for ctrl in refs["controllers"]:
                step_key = ("backend", "create", "", ctrl)
                if step_key not in seen_steps:
                    step = self._create_controller_step(ctrl, step_counter)
                    steps.append(step)
                    seen_steps.add(step_key)
                    step_counter += 1

        if refs.get("models"):
            for model in refs["models"]:
                step_key = ("backend", "create", "", model)
                if step_key not in seen_steps:
                    step = self._create_model_step(model, step_counter)
                    steps.append(step)
                    seen_steps.add(step_key)
                    step_counter += 1

        if refs.get("vueComponents"):
            for vue in refs["vueComponents"]:
                step_key = ("frontend", "create", "", vue)
                if step_key not in seen_steps:
                    step = self._create_vue_step(vue, step_counter)
                    steps.append(step)
                    seen_steps.add(step_key)
                    step_counter += 1

        # Fallback: generate detailed steps from analysis if no inputs
        if not steps:
            steps = self._generate_detailed_steps_from_analysis(inventory, refs)
            if not steps:
                steps = self._generate_minimal_steps()
            return steps

        # Auto-wire dependencies and assign priority/risk
        steps = self._autowire_dependencies(steps)

        # CLAUDE ENHANCEMENT: Get Laravel pattern suggestions
        laravel_patterns = self.enhancer.suggest_laravel_patterns(inventory)

        # Add additional steps based on Laravel pattern suggestions
        if laravel_patterns.get("middleware"):
            for middleware_suggestion in laravel_patterns["middleware"]:
                # Only add if not already in steps
                if not any("middleware" in s.title.lower() for s in steps):
                    steps.append(Step(
                        id=f"s{len(steps)+1:03d}",
                        phase="implementation",
                        title="Create Middleware",
                        description=middleware_suggestion,
                        priority=norm_priority("medium") or "medium",
                        type="middleware",
                        estimatedTime="30m",
                        category="backend",
                        action="create",
                        files=[],
                        risk=norm_risk("low"),
                    ))

        # CLAUDE ENHANCEMENT: Enhance step descriptions with code context
        steps = self.enhancer.enhance_step_descriptions(steps, inventory)

        return steps

    def _categorize_file(self, file_path: str, file_type: str) -> str:
        """Categorize file into db/backend/frontend/test/docs."""
        lower_path = file_path.lower()
        if "migration" in lower_path or file_type == "migration":
            return "db"
        elif file_type in ["php", "controller", "model"] or ".php" in lower_path:
            return "backend"
        elif file_type in ["vue", "js", "component"] or ".vue" in lower_path or ".js" in lower_path:
            return "frontend"
        elif "test" in lower_path or file_type == "test":
            return "test"
        elif "doc" in lower_path or file_type == "doc":
            return "docs"
        return "backend"

    def _create_step_from_path(
        self, file_path: str, file_type: str, counter: int
    ) -> Step:
        """Create step from path match."""
        category = self._categorize_file(file_path, file_type)
        action = "migrate"

        # Determine priority and risk based on category
        priority, risk = self._get_priority_risk(category, action)

        # Estimate time
        estimate = self._estimate_time(category)

        return Step(
            id=f"s{counter:03d}",
            phase="migration",
            title=f"Migrate {file_path.split('/')[-1]}",
            description=f"Migrate legacy file to new architecture",
            priority=priority,
            type=category,
            estimatedTime=estimate,
            category=category,
            action=action,
            files=[File(path=file_path, action=action)],
            risk=risk,
        )

    def _create_step_from_hint(
        self, rec: Dict[str, Any], counter: int
    ) -> tuple:
        """Create step from mapping hint with target_file."""
        rec_type = rec.get("type", "implementation")
        priority, risk = self._get_priority_risk("backend", "migrate")

        target_file = ""
        action = "migrate"
        category = "backend"

        if rec_type == "model_creation":
            model_name = rec.get("modelName", "Model")
            target_file = f"laravel/app/Models/{model_name}.php"
            action = "create"
            category = "backend"
            title = f"Create Model: {model_name}"
            description = f"Create Laravel Eloquent model with fillable fields and relationships"
            files = [File(path=target_file, action=action)]
            estimate = "40m"

        elif rec_type == "api_migration":
            title = f"Migrate API: {rec.get('description', 'Endpoint')}"
            description = rec.get("description", "")
            category = "backend"
            files = []
            estimate = "40m"

        elif rec_type == "validation":
            class_name = rec.get("suggestedClass", "Request")
            target_file = f"laravel/app/Http/Requests/{class_name}.php"
            action = "create"
            category = "backend"
            title = f"Create Validation: {class_name}"
            description = "Create FormRequest class with validation rules"
            files = [File(path=target_file, action=action)]
            estimate = "20m"

        elif rec_type == "vue_component":
            comp_name = rec.get("suggestedComponent", "Component")
            target_file = f"laravel/resources/app/src/components/{comp_name}.vue"
            action = "create"
            category = "frontend"
            title = f"Create Vue Component: {comp_name}"
            description = "Create Vue.js component with template, script, and style"
            files = [File(path=target_file, action=action)]
            estimate = "35m"

        else:
            title = rec.get("description", f"Step {counter}")
            description = rec.get("details", "")
            category = "backend"
            files = []
            estimate = "40m"

        priority, risk = self._get_priority_risk(category, action)

        step = Step(
            id=f"s{counter:03d}",
            phase="implementation",
            title=title,
            description=description,
            priority=priority,
            type=rec_type,
            estimatedTime=estimate,
            category=category,
            action=action,
            files=files,
            risk=risk,
        )

        step_key = (category, action, files[0].path if files else "", target_file)
        return step, step_key

    def _create_controller_step(self, ctrl_name: str, counter: int) -> Step:
        """Create step for controller from refs."""
        target_file = f"laravel/app/Http/Controllers/{ctrl_name}Controller.php"
        priority, risk = self._get_priority_risk("backend", "create")

        return Step(
            id=f"s{counter:03d}",
            phase="implementation",
            title=f"Create Controller: {ctrl_name}",
            description=f"Implement {ctrl_name}Controller with CRUD operations",
            priority=priority,
            type="controller",
            estimatedTime="40m",
            category="backend",
            action="create",
            files=[File(path=target_file, action="create")],
            risk=risk,
        )

    def _create_model_step(self, model_name: str, counter: int) -> Step:
        """Create step for model from refs."""
        target_file = f"laravel/app/Models/{model_name}.php"
        priority, risk = self._get_priority_risk("backend", "create")

        return Step(
            id=f"s{counter:03d}",
            phase="implementation",
            title=f"Create Model: {model_name}",
            description=f"Create Eloquent model {model_name} with relationships",
            priority=priority,
            type="model",
            estimatedTime="40m",
            category="backend",
            action="create",
            files=[File(path=target_file, action="create")],
            risk=risk,
        )

    def _create_vue_step(self, vue_name: str, counter: int) -> Step:
        """Create step for Vue component from refs."""
        target_file = f"laravel/resources/app/src/components/{vue_name}.vue"
        priority, risk = self._get_priority_risk("frontend", "create")

        return Step(
            id=f"s{counter:03d}",
            phase="implementation",
            title=f"Create Vue Component: {vue_name}",
            description=f"Implement {vue_name} component with template and logic",
            priority=priority,
            type="vue_component",
            estimatedTime="35m",
            category="frontend",
            action="create",
            files=[File(path=target_file, action="create")],
            risk=risk,
        )

    def _get_priority_risk(self, category: str, action: str) -> tuple:
        """Assign default priority and risk based on category."""
        if category in ["db", "backend"]:
            return (norm_priority("P1") or "high", norm_risk("medium"))
        elif category == "frontend":
            return (norm_priority("P2") or "medium", norm_risk("medium"))
        elif action == "migrate" and category == "db":
            return (norm_priority("P1") or "high", norm_risk("high"))
        elif category in ["test", "docs"]:
            return (norm_priority("P2") or "medium", norm_risk("low"))
        return (norm_priority("P2") or "medium", norm_risk("medium"))

    def _estimate_time(self, category: str) -> str:
        """Estimate time based on category."""
        times = {
            "db": "20m",
            "backend": "40m",
            "frontend": "35m",
            "test": "25m",
            "docs": "10m",
        }
        return times.get(category, "30m")

    def _autowire_dependencies(self, steps: List[Step]) -> List[Step]:
        """Auto-wire dependencies: db → backend → routes → frontend → tests → docs."""
        # Group steps by category
        steps_by_category = {
            "db": [],
            "backend": [],
            "routes": [],
            "frontend": [],
            "test": [],
            "docs": [],
        }

        for step in steps:
            category = getattr(step, "category", step.type)
            if category in steps_by_category:
                steps_by_category[category].append(step.id)

        # Wire dependencies
        for step in steps:
            category = getattr(step, "category", step.type)

            if category == "backend" and steps_by_category["db"]:
                step.dependencies = steps_by_category["db"]
            elif category == "routes" and steps_by_category["backend"]:
                step.dependencies = steps_by_category["backend"]
            elif category == "frontend" and steps_by_category["routes"]:
                step.dependencies = steps_by_category["routes"]
            elif category == "test" and steps_by_category["frontend"]:
                step.dependencies = steps_by_category["frontend"]
            elif category == "docs" and steps_by_category["test"]:
                step.dependencies = steps_by_category["test"]

        return steps

    def _recommendation_to_step(self, rec: Dict[str, Any], counter: int) -> Step:
        """Convert recommendation to implementation step."""
        rec_type = rec.get("type", "implementation")
        priority = rec.get("priority", "medium")

        # Generate title and description based on type
        if rec_type == "model_creation":
            title = f"Create Model: {rec.get('modelName', 'Unknown')}"
            description = f"Create Laravel Eloquent model with fillable fields and relationships"
            files = [File(path=f"laravel/app/Models/{rec.get('modelName', 'Model')}.php", action="create")]
        elif rec_type == "api_migration":
            title = f"Migrate API: {rec.get('description', 'Endpoint')}"
            description = rec.get("description", "")
            files = []
        elif rec_type == "validation":
            title = f"Create Validation: {rec.get('suggestedClass', 'Request')}"
            description = "Create FormRequest class with validation rules"
            files = [File(path=f"laravel/app/Http/Requests/{rec.get('suggestedClass', 'Request')}.php", action="create")]
        elif rec_type == "vue_component":
            title = f"Create Vue Component: {rec.get('suggestedComponent', 'Component')}"
            description = "Create Vue.js component with template, script, and style"
            files = [File(path=f"laravel/resources/app/src/components/{rec.get('suggestedComponent', 'Component')}.vue", action="create")]
        else:
            title = rec.get("description", f"Step {counter}")
            description = rec.get("details", "")
            files = []

        return Step(
            id=f"step-{counter:03d}",
            phase="implementation",
            title=title,
            description=description,
            priority=priority,
            type=rec_type,
            estimatedTime="2h",
            files=files,
        )

    def _generate_detailed_steps_from_analysis(
        self, inventory: Dict[str, Any], refs: Dict[str, Any]
    ) -> List[Step]:
        """Generate detailed steps from analysis data with specific file paths and line numbers."""
        steps = []
        step_counter = 1

        # Extract functions and use Claude's mapping logic
        functions = self.enhancer._extract_functions(inventory)
        queries = self.enhancer._extract_queries(inventory)

        if not functions and not queries:
            return []

        # Get controller name from refs or infer from feature
        controller_name = None
        if refs.get("controllers"):
            controller_name = refs["controllers"][0]
        elif refs.get("feature", {}).get("route"):
            route_parts = refs["feature"]["route"].split("/")
            controller_name = route_parts[-1].title() if route_parts else "Feature"

        if not controller_name:
            return []

        # Use Claude's function mapping to determine controller methods
        function_mappings = self.enhancer.map_functions_to_controllers(functions)

        # Step 1: Create Controller with specific methods
        if function_mappings:
            # Get source file path from first function
            source_file = function_mappings[0]["source"]["file"] if function_mappings else ""

            methods_desc = []
            for mapping in function_mappings:
                source = mapping["source"]
                target = mapping["target"]
                methods_desc.append(
                    f"{target['method']}() from {source['function']}() [{source['file']}:{source['line']}]"
                )

            controller_file = f"laravel/app/Http/Controllers/{controller_name}Controller.php"
            description = (
                f"Migrate from: {source_file}\n\n"
                f"Create {controller_name}Controller with {len(function_mappings)} methods:\n"
                + "\n".join(f"- {desc}" for desc in methods_desc)
            )

            steps.append(Step(
                id=f"s{step_counter:03d}",
                phase="implementation",
                title=f"Create {controller_name}Controller",
                description=description,
                priority=norm_priority("high") or "high",
                type="controller",
                estimatedTime=f"{len(function_mappings) * 30}m",
                category="backend",
                action="create",
                files=[File(path=controller_file, action="create")],
                risk=norm_risk("medium"),
            ))
            step_counter += 1

        # Step 2: Create Model if queries found
        if queries:
            # Extract table names from queries
            table_names = set()
            for query in queries:
                query_text = query.get("query", "").upper()
                if "FROM" in query_text:
                    parts = query_text.split("FROM")[1].split()
                    if parts:
                        table_name = parts[0].strip().strip("'\"").strip("`")
                        table_names.add(table_name)

            for table in table_names:
                model_name = table.rstrip("s").capitalize()
                model_file = f"laravel/app/Models/{model_name}.php"

                # Get queries for this table with file paths
                relevant_queries = [
                    q for q in queries
                    if table.lower() in q.get("query", "").lower()
                ]

                query_locations = [
                    f"[{q.get('file')}:{q.get('line')}]" for q in relevant_queries
                ]

                # Get source file from first query
                source_file = relevant_queries[0].get("file", "") if relevant_queries else ""

                description = (
                    f"Migrate from: {source_file}\n\n"
                    f"Create Eloquent model {model_name} for {table} table.\n"
                    f"Replaces {len(query_locations)} direct SQL queries at:\n"
                    + "\n".join(f"- {loc}" for loc in query_locations)
                )

                steps.append(Step(
                    id=f"s{step_counter:03d}",
                    phase="implementation",
                    title=f"Create {model_name} Model",
                    description=description,
                    priority=norm_priority("high") or "high",
                    type="model",
                    estimatedTime="40m",
                    category="backend",
                    action="create",
                    files=[File(path=model_file, action="create")],
                    risk=norm_risk("medium"),
                    dependencies=[steps[0].id] if steps else [],
                ))
                step_counter += 1

        # Step 3: Create Routes
        if function_mappings:
            routes_file = "laravel/routes/api.php"
            route_count = len(function_mappings)

            route_details = []
            for mapping in function_mappings:
                target = mapping["target"]
                route_details.append(
                    f"{target['http_method']} {target['route_suffix'] or '/'}"
                )

            description = (
                f"Add {route_count} API routes:\n"
                + "\n".join(f"- {detail}" for detail in route_details)
            )

            steps.append(Step(
                id=f"s{step_counter:03d}",
                phase="implementation",
                title="Create API Routes",
                description=description,
                priority=norm_priority("medium") or "medium",
                type="routes",
                estimatedTime="20m",
                category="backend",
                action="edit",
                files=[File(path=routes_file, action="edit")],
                risk=norm_risk("low"),
                dependencies=[steps[0].id] if steps else [],
            ))
            step_counter += 1

        # Step 4: Create Request Validation
        if functions:
            request_file = f"laravel/app/Http/Requests/Store{controller_name}Request.php"

            description = (
                f"Create FormRequest validation class for {controller_name} operations.\n"
                "Validate input data before processing in controller methods."
            )

            steps.append(Step(
                id=f"s{step_counter:03d}",
                phase="implementation",
                title=f"Create Validation Request",
                description=description,
                priority=norm_priority("medium") or "medium",
                type="validation",
                estimatedTime="30m",
                category="backend",
                action="create",
                files=[File(path=request_file, action="create")],
                risk=norm_risk("low"),
                dependencies=[steps[0].id] if steps else [],
            ))
            step_counter += 1

        # Step 5: Vue Components (if needed)
        feature_route = refs.get("feature", {}).get("route", "")
        task_description = refs.get("feature", {}).get("description", "")
        vue_components = self.enhancer.detect_vue_components(feature_route, task_description, inventory)

        if vue_components:
            for vue_component in vue_components:
                description = (
                    f"Create {vue_component['name']} Vue component\n\n"
                    f"{vue_component['description']}\n\n"
                    f"Features:\n" + "\n".join(f"- {feat}" for feat in vue_component['features'])
                )

                steps.append(Step(
                    id=f"s{step_counter:03d}",
                    phase="implementation",
                    title=f"Create {vue_component['name']} Component",
                    description=description,
                    priority=norm_priority("medium") or "medium",
                    type="vue_component",
                    estimatedTime="45m",
                    category="frontend",
                    action="create",
                    files=[File(path=vue_component['path'], action="create")],
                    risk=norm_risk("low"),
                    dependencies=[steps[0].id] if steps else [],
                ))
                step_counter += 1

        # Step 6: Testing
        if steps:
            test_file = f"laravel/tests/Feature/{controller_name}ControllerTest.php"

            description = (
                f"Create feature tests for {controller_name}Controller.\n"
                f"Test all {len(function_mappings)} controller methods with valid/invalid inputs."
            )

            steps.append(Step(
                id=f"s{step_counter:03d}",
                phase="testing",
                title=f"Create Feature Tests",
                description=description,
                priority=norm_priority("medium") or "medium",
                type="testing",
                estimatedTime="1h",
                category="test",
                action="create",
                files=[File(path=test_file, action="create")],
                risk=norm_risk("low"),
                dependencies=[s.id for s in steps],
            ))

        return steps

    def _generate_minimal_steps(self) -> List[Step]:
        """Generate minimal fallback steps when inputs are sparse."""
        return [
            Step(
                id="step-001",
                phase="setup",
                title="Review analysis outputs",
                description="Review inventory.json, mapping.hints.json, and planner.refs.json from Analysis Agent",
                priority=norm_priority("high") or "high",
                type="review",
                estimatedTime="30m",
            ),
            Step(
                id="step-002",
                phase="implementation",
                title="Implement core functionality",
                description="Implement the main feature based on analysis recommendations",
                priority=norm_priority("high") or "high",
                type="implementation",
                estimatedTime="4h",
                dependencies=["step-001"],
            ),
            Step(
                id="step-003",
                phase="testing",
                title="Write and run tests",
                description="Create unit and integration tests for new functionality",
                priority=norm_priority("medium") or "medium",
                type="testing",
                estimatedTime="2h",
                dependencies=["step-002"],
            ),
        ]

    def _extract_dependencies(
        self, hints: Dict[str, Any], inventory: Dict[str, Any],
        feature_route: str, task_description: str
    ) -> Dependencies:
        """Extract package and service dependencies."""
        packages = Packages()
        services = []

        # Check hints for package requirements
        if hints.get("dependencies", {}).get("packages"):
            pkg_hints = hints["dependencies"]["packages"]
            packages.composer = pkg_hints.get("composer", [])
            packages.npm = pkg_hints.get("npm", [])

        # CLAUDE ENHANCEMENT: Suggest packages based on feature requirements
        suggested_packages = self.enhancer.suggest_packages(
            feature_route, task_description, inventory
        )
        packages.composer.extend(suggested_packages["composer"])
        packages.npm.extend(suggested_packages["npm"])

        # Remove duplicates while preserving order
        packages.composer = list(dict.fromkeys(packages.composer))
        packages.npm = list(dict.fromkeys(packages.npm))

        # Check inventory for existing services
        if inventory.get("laravel", {}).get("services"):
            services = [s.get("name", "") for s in inventory["laravel"]["services"]]

        return Dependencies(packages=packages, services=services)

    def _identify_risks(self, hints: Dict[str, Any], inventory: Dict[str, Any]) -> List[Risk]:
        """Identify potential risks from analysis."""
        risks = []

        # CLAUDE ENHANCEMENT: Use code analysis for risk identification
        enhanced_risks = self.enhancer.identify_risks(inventory)
        for risk_data in enhanced_risks:
            risks.append(
                Risk(
                    severity=risk_data.get("severity", "medium"),
                    description=risk_data.get("description", ""),
                    mitigation=risk_data.get("mitigation", ""),
                )
            )

        # Check for missing validation (fallback)
        if not hints.get("recommendations", []) and not risks:
            risks.append(
                Risk(
                    severity="low",
                    description="No validation recommendations found",
                    mitigation="Review input validation requirements manually",
                )
            )

        # Check for security concerns from inventory
        if inventory.get("security_concerns"):
            for concern in inventory["security_concerns"]:
                risks.append(
                    Risk(
                        severity=concern.get("severity", "medium"),
                        description=concern.get("description", ""),
                        mitigation=concern.get("mitigation", "Review and address security concern"),
                    )
                )

        return risks

    def _generate_testing(self, hints: Dict[str, Any], refs: Dict[str, Any]) -> Testing:
        """Generate testing strategy."""
        testing = Testing()

        # Generate test suggestions based on hints
        if hints.get("recommendations"):
            for rec in hints["recommendations"]:
                if rec.get("type") == "model_creation":
                    testing.unit_tests.append(f"Test {rec.get('modelName', 'Model')} model CRUD operations")
                elif rec.get("type") == "api_migration":
                    testing.integration_tests.append(f"Test API endpoint: {rec.get('description', 'endpoint')}")
                elif rec.get("type") == "vue_component":
                    testing.e2e_tests.append(f"Test Vue component: {rec.get('suggestedComponent', 'component')}")

        # Fallback testing
        if not testing.unit_tests and not testing.integration_tests:
            testing.unit_tests.append("Create unit tests for new models and services")
            testing.integration_tests.append("Create integration tests for API endpoints")
            testing.e2e_tests.append("Create E2E tests for user workflows")

        return testing

    def _parse_effort(self, effort_str: str) -> int:
        """Parse effort string to hours (e.g., '2h' -> 2, '1d' -> 8)."""
        effort_str = effort_str.lower().strip()
        if "h" in effort_str:
            return int(effort_str.replace("h", "").strip())
        elif "d" in effort_str:
            return int(effort_str.replace("d", "").strip()) * 8
        return 1
