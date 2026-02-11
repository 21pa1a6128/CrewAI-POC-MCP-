#!/usr/bin/env python
import os
import re
import sys
import time
import warnings
from functools import wraps
from typing import Optional

from crewai import Crew, Process
from engineering_team.crew import EngineeringTeam

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")


def exponential_backoff_retry(max_retries=5, initial_delay=2):
    """Decorator for exponential backoff retry with rate limit handling."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            retry_count = 0
            delay = initial_delay
            while retry_count < max_retries:
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    error_msg = str(e)
                    if (
                        "rate_limit" in error_msg.lower()
                        or "429" in error_msg
                        or "RateLimitError" in str(type(e).__name__)
                    ):
                        retry_count += 1

                        wait_time_match = re.search(
                            r"try again in (?:(\d+)m)?([\d.]+)s",
                            error_msg,
                            re.IGNORECASE,
                        )
                        if wait_time_match:
                            wait_minutes = int(wait_time_match.group(1) or 0)
                            wait_seconds = float(wait_time_match.group(2))
                            wait_total_seconds = (wait_minutes * 60) + wait_seconds
                            delay = min(wait_total_seconds + 1, 900)
                            delay_minutes = int(delay // 60)
                            delay_secs = int(delay % 60)
                            print(
                                f"Rate limit detected. API suggests waiting {delay_minutes}m {delay_secs}s. "
                                f"Retrying in {delay:.1f}s (attempt {retry_count}/{max_retries})..."
                            )
                        else:
                            print(
                                f"Rate limit detected. Retrying in {delay}s "
                                f"(attempt {retry_count}/{max_retries})..."
                            )
                            delay = min(delay * 2, 900)

                        if retry_count >= max_retries:
                            raise RuntimeError(
                                f"Rate limit exceeded after {max_retries} retries. "
                                "Please try again later or switch to a different LLM provider."
                            )

                        time.sleep(delay)
                    else:
                        raise

        return wrapper

    return decorator


# Create engineering_team root output directory if it doesn't exist.
_root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.makedirs(os.path.join(_root_dir, "output"), exist_ok=True)


requirements = """
A simple account management system for a trading simulation platform.
The system should allow users to create an account, deposit funds, and withdraw funds.
The system should allow users to record that they have bought or sold shares, providing a quantity.
The system should calculate the total value of the user's portfolio, and the profit or loss from the initial deposit.
The system should be able to report the holdings of the user at any point in time.
The system should be able to report the profit or loss of the user at any point in time.
The system should be able to list the transactions that the user has made over time.
The system should prevent the user from withdrawing funds that would leave them with a negative balance, or
 from buying more shares than they can afford, or selling shares that they don't have.
 The system has access to a function get_share_price(symbol) which returns the current price of a share, and includes a test implementation that returns fixed prices for AAPL, TSLA, GOOGL.
"""
module_name = "accounts.py"
class_name = "Account"


def _using_groq(selected_llm: Optional[str]) -> bool:
    if selected_llm:
        return selected_llm.lower().startswith("groq/")

    agents_cfg_file = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config", "agents.yaml"
    )
    try:
        with open(agents_cfg_file, "r", encoding="utf-8") as f:
            agents_text = f.read()
    except Exception:
        agents_text = ""
    return "groq/" in agents_text.lower()


def _ensure_llm_support(selected_llm: Optional[str]):
    from crewai.llm import LITELLM_AVAILABLE

    if _using_groq(selected_llm) and not LITELLM_AVAILABLE:
        raise RuntimeError(
            "Groq models are configured but LiteLLM (litellm) is not installed.\n"
            "Install litellm (pip install litellm) and set GROQ_API_KEY in environment or .env.\n"
            "See engineering_team/GROQ_README.md for details."
        )


def _create_team(llm_model: Optional[str], fallback_llm: Optional[str]) -> EngineeringTeam:
    team = EngineeringTeam()
    if llm_model:
        team.set_llm_override(llm_model)
    if fallback_llm:
        team.set_fallback_llm(fallback_llm)
    return team


def _override_agents_yaml_llm(selected_llm: Optional[str]):
    """Override llm for all agents in config/agents.yaml at runtime."""
    if not selected_llm:
        return

    agents_cfg_file = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config", "agents.yaml"
    )

    with open(agents_cfg_file, "r", encoding="utf-8") as f:
        original_text = f.read()

    try:
        import yaml  # type: ignore

        data = yaml.safe_load(original_text) or {}
        if isinstance(data, dict):
            for agent_name, cfg in data.items():
                if isinstance(cfg, dict):
                    cfg["llm"] = selected_llm
            updated_text = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
        else:
            updated_text = original_text
    except Exception:
        # Fallback: replace any existing indented llm lines.
        updated_text = re.sub(
            r"(?m)^(\s*llm:\s*).*$",
            rf"\1{selected_llm}",
            original_text,
        )

    with open(agents_cfg_file, "w", encoding="utf-8") as f:
        f.write(updated_text)

    print(f"Runtime YAML override applied to all agents: {selected_llm}")


def run_workflow(
    requirements_text: str,
    module_name_text: str,
    class_name_text: str,
    llm_model: Optional[str] = None,
    max_iterations: int = 3,
):
    """Run design once, then iterate code+review until approved, then generate frontend+tests."""
    base_inputs = {
        "requirements": requirements_text,
        "module_name": module_name_text,
        "class_name": class_name_text,
    }

    _ensure_llm_support(llm_model)
    fallback_llm = os.getenv("FALLBACK_LLM")
    _override_agents_yaml_llm(llm_model)

    orig_cwd = os.getcwd()
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    os.chdir(root_dir)

    output_dir = os.path.join(root_dir, "output")
    os.makedirs(output_dir, exist_ok=True)

    if output_dir not in sys.path:
        sys.path.insert(0, output_dir)

    try:
        current_code = ""
        current_design = ""
        reviewer_feedback = ""

        print("\nGenerating initial design...")
        design_team = _create_team(llm_model, fallback_llm)
        design_crew = Crew(
            agents=[design_team.engineering_lead()],
            tasks=[design_team.design_task()],
            process=Process.sequential,
            verbose=True,
        )

        @exponential_backoff_retry(max_retries=5, initial_delay=2)
        def execute_design():
            print("Executing design task...")
            return design_crew.kickoff(inputs=base_inputs)

        execute_design()

        design_file = os.path.join(output_dir, f"{module_name_text}_design.md")
        if os.path.exists(design_file):
            with open(design_file, "r", encoding="utf-8") as f:
                current_design = f.read()
        else:
            print("Design file not found after design step, continuing with empty design context.")

        iteration = 0
        while iteration < max_iterations:
            iteration += 1
            print(f"\nStarting code iteration {iteration}/{max_iterations}")

            inputs = base_inputs.copy()
            inputs["existing_design"] = current_design or ""
            inputs["existing_code"] = current_code or ""
            inputs["reviewer_feedback"] = reviewer_feedback or ""

            iteration_team = _create_team(llm_model, fallback_llm)
            iteration_crew = Crew(
                agents=[iteration_team.backend_engineer(), iteration_team.code_reviewer()],
                tasks=[iteration_team.code_task(), iteration_team.code_review_task()],
                process=Process.sequential,
                verbose=True,
            )

            @exponential_backoff_retry(max_retries=5, initial_delay=2)
            def execute_iteration():
                print(f"Executing code/review iteration {iteration}...")
                return iteration_crew.kickoff(inputs=inputs)

            execute_iteration()

            code_file = os.path.join(output_dir, module_name_text)
            review_file = os.path.join(output_dir, f"{module_name_text}_review.md")

            if os.path.exists(code_file):
                with open(code_file, "r", encoding="utf-8") as f:
                    current_code = f.read()

            if not os.path.exists(review_file):
                print("Review file not found. Proceeding with current implementation.")
                break

            with open(review_file, "r", encoding="utf-8") as f:
                review_content = f.read()

            print(f"\nReview output from iteration {iteration}:")
            print(review_content[:500] + "..." if len(review_content) > 500 else review_content)

            status_match = re.search(
                r"STATUS:\s*(APPROVED|CHANGES_REQUIRED)", review_content, re.IGNORECASE
            )
            confidence_match = re.search(r"CONFIDENCE:\s*([0-9.]+)", review_content, re.IGNORECASE)

            status = status_match.group(1).upper() if status_match else "UNKNOWN"
            try:
                confidence = float(confidence_match.group(1)) if confidence_match else 0.0
            except ValueError:
                confidence = 0.0

            print(f"Parsed review status: '{status}', confidence: {confidence}")

            if status == "APPROVED" or confidence >= 0.85:
                print(f"Code approved in iteration {iteration}.")
                break

            if status == "CHANGES_REQUIRED" and iteration < max_iterations:
                reviewer_feedback = review_content
                print(f"Changes required. Continuing to iteration {iteration + 1}...")
                continue

            print(
                f"Maximum iterations reached ({iteration}/{max_iterations}) or review inconclusive. "
                "Proceeding with current implementation."
            )
            break

        print("Generating frontend and tests...")
        final_inputs = base_inputs.copy()
        final_inputs["existing_design"] = current_design or ""
        final_inputs["existing_code"] = current_code or ""
        final_inputs["reviewer_feedback"] = reviewer_feedback or ""

        final_team = _create_team(llm_model, fallback_llm)
        final_crew = Crew(
            agents=[final_team.frontend_engineer(), final_team.test_engineer()],
            tasks=[final_team.frontend_task(), final_team.test_task()],
            process=Process.sequential,
            verbose=True,
        )

        @exponential_backoff_retry(max_retries=5, initial_delay=2)
        def execute_final():
            print("Executing final tasks (frontend + tests)...")
            return final_crew.kickoff(inputs=final_inputs)

        final_result = execute_final()

        repo_url = os.getenv("GITHUB_REPO_URL")
        if repo_url:
            try:
                from .git_push import gitpush

                gitpush(repo_url)
                print("Code pushed to GitHub successfully.")
            except Exception as e:
                print(f"Failed to push to GitHub: {repo_url} {e}")

        print("Complete engineering process finished.")
        return final_result

    finally:
        os.chdir(orig_cwd)


def run(
    requirements_text: str = requirements,
    module_name_text: str = module_name,
    class_name_text: str = class_name,
    llm_model: Optional[str] = None,
    max_iterations: int = 3,
):
    """Backward-compatible wrapper used by CLI and other callers."""
    return run_workflow(
        requirements_text=requirements_text,
        module_name_text=module_name_text,
        class_name_text=class_name_text,
        llm_model=llm_model,
        max_iterations=max_iterations,
    )


def start_ui():
    # Launch the web UI (Gradio)
    from engineering_team.ui import start_ui as _start_ui

    _start_ui()


def _get_cli_arg(flag: str) -> Optional[str]:
    if flag not in sys.argv:
        return None
    idx = sys.argv.index(flag)
    if idx + 1 >= len(sys.argv):
        raise ValueError(f"Missing value for {flag}")
    return sys.argv[idx + 1]


if __name__ == "__main__":
    # Default behavior: launch the web UI. Pass --cli to run the crew directly.
    if "--cli" in sys.argv:
        cli_llm = _get_cli_arg("--llm") or os.getenv("LLM_MODEL")
        cli_max_iterations = _get_cli_arg("--max-iterations")
        max_iterations = int(cli_max_iterations) if cli_max_iterations else 3
        run(llm_model=cli_llm, max_iterations=max_iterations)
    else:
        start_ui()
