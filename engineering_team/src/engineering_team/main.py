#!/usr/bin/env python
import sys
import warnings
import os
import asyncio
import time
from datetime import datetime
from functools import wraps
import re

from crewai import Crew, Process
from engineering_team.crew import EngineeringTeam

warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")


def exponential_backoff_retry(max_retries=5, initial_delay=2):
    """Decorator for exponential backoff retry with rate limit handling"""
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
                    # Check for rate limit errors
                    if 'rate_limit' in error_msg.lower() or '429' in error_msg or 'RateLimitError' in str(type(e).__name__):
                        retry_count += 1

                        # Try to extract wait time from error message (e.g., "try again in 1m29.856s" or "6m15.84s")
                        wait_time_match = re.search(r'try again in ([\d.]+)s', error_msg, re.IGNORECASE)
                        if wait_time_match:
                            wait_seconds = float(wait_time_match.group(1))
                            # Use the API's suggested wait time, but cap at 15 minutes
                            delay = min(wait_seconds + 1, 900)  # Add 1s buffer, max 15 minutes
                            wait_minutes = int(delay // 60)
                            wait_secs = int(delay % 60)
                            print(f"⏳ Rate limit detected. API suggests waiting {wait_minutes}m {wait_secs}s. Retrying in {delay:.1f}s (attempt {retry_count}/{max_retries})...")
                        else:
                            print(f"⏳ Rate limit detected. Retrying in {delay}s (attempt {retry_count}/{max_retries})...")
                            delay = min(delay * 2, 900)  # Exponential backoff, max 15 minutes

                        if retry_count >= max_retries:
                            if wait_time_match:
                                wait_seconds = float(wait_time_match.group(1))
                                wait_minutes = int(wait_seconds // 60)
                                wait_secs = int(wait_seconds % 60)
                                raise RuntimeError(
                                    f"Rate limit exceeded after {max_retries} retries.\n"
                                    f"Please try again in {wait_minutes}m {wait_secs}s (or switch to a different LLM provider)."
                                )
                            raise RuntimeError(f"Rate limit exceeded after {max_retries} retries. Please try again later or switch to a different LLM provider.")

                        time.sleep(delay)
                    else:
                        raise

        return wrapper
    return decorator

# Create engineering_team root output directory if it doesn't exist
_root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# output folder lives in the project engineering_team root (next to src)
os.makedirs(os.path.join(_root_dir, 'output'), exist_ok=True)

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


def run():
    """
    Run the engineering crew with iterative code review and improvement.
    """
    base_inputs = {
        'requirements': requirements,
        'module_name': module_name,
        'class_name': class_name
    }

    # Before running, ensure required LLM support is available (e.g., LiteLLM for Groq)
    from crewai.llm import LITELLM_AVAILABLE
    # Detect if config references Groq models
    agents_cfg_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config', 'agents.yaml')
    try:
        with open(agents_cfg_file, 'r', encoding='utf-8') as f:
            agents_text = f.read()
    except Exception:
        agents_text = ''

    if 'groq/' in agents_text and not LITELLM_AVAILABLE:
        raise RuntimeError(
            'Groq models are configured but LiteLLM (litellm) is not installed.\n'
            'Install litellm (pip install litellm) and set GROQ_API_KEY in environment or .env.\n'
            'See engineering_team/GROQ_README.md for details.'
        )

    # Configure fallback LLM if specified
    fallback_llm = os.getenv("FALLBACK_LLM")
    if fallback_llm:
        print(f"🔧 Configuring fallback LLM: {fallback_llm}")
        EngineeringTeam().set_fallback_llm(fallback_llm)

    # Run the crew from the engineering_team root so outputs land in engineering_team/output
    orig_cwd = os.getcwd()
    package_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    os.chdir(root_dir)

    # Ensure output is created and importable
    output_dir = os.path.join(root_dir, 'output')
    os.makedirs(output_dir, exist_ok=True)

    import sys
    if output_dir not in sys.path:
        sys.path.insert(0, output_dir)

    try:
        max_iterations = 3
        iteration = 0
        reviewer_feedback = ""

        while iteration < max_iterations:
            iteration += 1
            print(f"\n🔄 Starting iteration {iteration}/{max_iterations}")

            # Prepare inputs with reviewer feedback if available
            inputs = base_inputs.copy()
            if reviewer_feedback:
                inputs['requirements'] = f"{requirements}\n\nPREVIOUS REVIEWER FEEDBACK (Address these issues):\n{reviewer_feedback}"

            # Create crew with conditional tasks based on iteration
            crew_instance = EngineeringTeam()

            if iteration == 1:
                # First iteration: run design -> code -> review
                tasks = [crew_instance.design_task(), crew_instance.code_task(), crew_instance.code_review_task()]
            else:
                # Subsequent iterations: run design -> code -> review (with feedback)
                tasks = [crew_instance.design_task(), crew_instance.code_task(), crew_instance.code_review_task()]

            crew = Crew(
                agents=[crew_instance.engineering_lead(), crew_instance.backend_engineer(), crew_instance.code_reviewer()],
                tasks=tasks,
                process=Process.sequential,
                verbose=True,
            )

            # Execute with rate limit handling
            @exponential_backoff_retry(max_retries=5, initial_delay=2)
            def execute_iteration():
                print(f"🚀 Executing iteration {iteration} with rate limit handling...")
                result = crew.kickoff(inputs=inputs)
                return result

            result = execute_iteration()

            # Check review output
            review_file = os.path.join(output_dir, f"{module_name}_review.md")
            if os.path.exists(review_file):
                with open(review_file, 'r', encoding='utf-8') as f:
                    review_content = f.read()

                print(f"\n📋 Review output from iteration {iteration}:")
                print(review_content[:500] + "..." if len(review_content) > 500 else review_content)

                # Parse review status and confidence
                status_match = re.search(r'STATUS:\s*(APPROVED|CHANGES_REQUIRED)', review_content, re.IGNORECASE)
                confidence_match = re.search(r'CONFIDENCE:\s*([0-9.]+)', review_content, re.IGNORECASE)

                status = status_match.group(1).upper() if status_match else "UNKNOWN"
                confidence = float(confidence_match.group(1)) if confidence_match else 0.0

                print(f"📊 Parsed Review Status: '{status}', Confidence: {confidence}")

                if status == "APPROVED" or confidence >= 0.85:
                    print(f"✅ Code approved in iteration {iteration}!")
                    break
                elif status == "CHANGES_REQUIRED" and iteration < max_iterations:
                    print(f"🔄 Changes required. Starting iteration {iteration + 1} with feedback...")
                    reviewer_feedback = review_content
                    continue
                else:
                    print(f"❌ Maximum iterations reached ({iteration}/{max_iterations}) or review failed. Proceeding with current implementation.")
                    break
            else:
                print(f"⚠️  Review file not found. Proceeding with current implementation.")
                break

        # Run final tasks (frontend and test) with approved code
        print("🎨 Generating frontend and tests...")
        final_crew = EngineeringTeam()
        final_tasks = [final_crew.frontend_task(), final_crew.test_task()]

        final_crew_obj = Crew(
            agents=[final_crew.frontend_engineer(), final_crew.test_engineer()],
            tasks=final_tasks,
            process=Process.sequential,
            verbose=True,
        )

        @exponential_backoff_retry(max_retries=5, initial_delay=2)
        def execute_final():
            print("🚀 Executing final tasks (frontend & tests)...")
            result = final_crew_obj.kickoff(inputs=base_inputs)
            return result

        final_result = execute_final()
        
        # Push to GitHub if repo URL is provided
        repo_url = os.getenv("GITHUB_REPO_URL")
        if repo_url:
            try:
                from .git_push import gitpush
                gitpush(repo_url)
                print("🚀 Code pushed to GitHub successfully!")
            except Exception as e:
                print(f"⚠️ Failed to push to GitHub: {repo_url} {e}")
        
        print("✅ Complete engineering process finished!")
        return final_result

    finally:
        os.chdir(orig_cwd)


def start_ui():
    # Launch the web UI (Gradio)
    from engineering_team.ui import start_ui as _start_ui
    _start_ui()


if __name__ == "__main__":
    import sys
    # Default behavior: launch the web UI. Pass --cli to run the crew directly.
    if '--cli' in sys.argv:
        run()
    else:
        start_ui()
