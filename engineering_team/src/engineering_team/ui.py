import os
import zipfile
from datetime import datetime
import gradio as gr
import time
from functools import wraps
import subprocess
import sys
import socket
import re

def find_available_port(start_port=7861, max_attempts=100):
    """Find an available port starting from start_port"""
    for port in range(start_port, start_port + max_attempts):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            result = sock.connect_ex(('127.0.0.1', port))
            sock.close()
            if result != 0:  # Port is available
                return port
        except:
            pass
    return None


def exponential_backoff_retry(max_retries=3, initial_delay=2):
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
                        
                        # Try to extract wait time from error message (e.g., "try again in 1m29.856s")
                        wait_time_match = re.search(r'try again in ([\d.]+)s', error_msg, re.IGNORECASE)
                        if wait_time_match:
                            wait_seconds = float(wait_time_match.group(1))
                            # Use the API's suggested wait time, but cap at 10 minutes
                            delay = min(wait_seconds + 1, 600)  # Add 1s buffer, max 10 minutes
                            wait_minutes = int(delay // 60)
                            wait_secs = int(delay % 60)
                            print(f"⏳ Rate limit detected. API suggests waiting {wait_minutes}m {wait_secs}s. Retrying in {delay:.1f}s (attempt {retry_count}/{max_retries})...")
                        else:
                            print(f"⏳ Rate limit detected. Retrying in {delay}s (attempt {retry_count}/{max_retries})...")
                            delay = min(delay * 2, 600)  # Exponential backoff, max 10 minutes
                        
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


def _zip_output(output_dir: str, target_zip: str):
    with zipfile.ZipFile(target_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(output_dir):
            for f in files:
                full = os.path.join(root, f)
                # skip zips produced by previous runs
                if os.path.abspath(full) == os.path.abspath(target_zip):
                    continue
                arcname = os.path.relpath(full, output_dir)
                zf.write(full, arcname)


def get_available_models(provider: str) -> list:
    """Get available models for the selected provider"""
    if provider == "OpenAI":
        return [
            "openai/gpt-4o",
            "openai/gpt-4o-mini",
            "openai/gpt-4-turbo",
            "openai/gpt-4",
            "openai/gpt-3.5-turbo"
        ]
    elif provider == "Groq":
        return [
            "groq/llama-3.3-70b-versatile",
            "groq/llama-3.1-70b-versatile",
            "groq/llama-3.1-8b-instant",
            "groq/llama-3.2-90b-text-preview",
            "groq/llama-3.2-11b-text-preview",
            "groq/llama-3.2-3b-text-preview",
            "groq/llama-3-70b-8192",
            "groq/llama-3-8b-8192",
            "groq/mixtral-8x7b-32768",
            "groq/gemma-7b-it"
        ]
    return []


def push_to_git_repo(output_dir: str, repo_url: str, branch_name: str) -> str:
    """Push the output folder to a git repository on a new branch."""
    try:
        import subprocess
        import shutil

        print(f"🔍 Starting git push process...")
        print(f"📁 Output dir: {output_dir}")
        print(f"📦 Repo URL: {repo_url}")
        print(f"🌿 Branch: {branch_name}")

        # Check if git is available
        if not shutil.which('git'):
            return "❌ Git is not installed or not in PATH. Please install Git first."

        # Check git version
        version_result = subprocess.run(['git', '--version'], capture_output=True, text=True)
        if version_result.returncode != 0:
            return f"❌ Git is not working properly: {version_result.stderr}"
        print(f"✅ Git version: {version_result.stdout.strip()}")

        # Validate inputs
        if not repo_url or not repo_url.strip():
            return "❌ Git repository URL is required"

        repo_url = repo_url.strip()

        # Basic validation for git URL format
        if not (repo_url.startswith('git@') or repo_url.startswith('https://') or repo_url.startswith('http://')):
            return "❌ Invalid git repository URL format. Use SSH (git@...) or HTTPS (https://...) format"

        if not branch_name or not branch_name.strip():
            return "❌ Branch name is required"

        branch_name = branch_name.strip()

        # Validate branch name (basic git branch name rules)
        if any(char in branch_name for char in [' ', '..', '~', '^', ':', '\\', '*', '?', '[', ']']):
            return "❌ Invalid branch name. Branch names cannot contain spaces or special characters like .. ~ ^ : \\ * ? [ ]"

        print("✅ Input validation passed")

        # Handle SSH host key for git operations
        env = os.environ.copy()
        if repo_url.startswith('git@'):
            hostname = repo_url.split('@')[1].split(':')[0]
            print(f"🌐 SSH hostname detected: {hostname}")

            # Try to add host key to known_hosts
            try:
                keyscan_result = subprocess.run(
                    ['ssh-keyscan', '-H', hostname],
                    capture_output=True,
                    text=True,
                    timeout=10
                )

                if keyscan_result.returncode == 0 and keyscan_result.stdout.strip():
                    known_hosts_path = os.path.expanduser('~/.ssh/known_hosts')
                    os.makedirs(os.path.dirname(known_hosts_path), exist_ok=True)

                    with open(known_hosts_path, 'a') as f:
                        f.write(keyscan_result.stdout)

                    print(f"✅ Added {hostname} host key to known_hosts")
                else:
                    print(f"⚠️ Could not retrieve host key for {hostname}")
            except Exception as e:
                print(f"⚠️ Host key setup failed: {str(e)}")

            # Configure SSH to be more permissive for git operations
            env['GIT_SSH_COMMAND'] = 'ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'

        # Create a temporary directory for the git operations
        import tempfile
        with tempfile.TemporaryDirectory() as temp_dir:
            print(f"📁 Working in temporary directory: {temp_dir}")

            # Clone the repository
            print(f"📥 Cloning repository: {repo_url}")
            clone_result = subprocess.run(
                ['git', 'clone', repo_url, temp_dir],
                capture_output=True,
                text=True,
                timeout=300,
                env=env
            )

            print(f"Clone return code: {clone_result.returncode}")
            if clone_result.stdout:
                print(f"Clone stdout: {clone_result.stdout}")
            if clone_result.stderr:
                print(f"Clone stderr: {clone_result.stderr}")

            if clone_result.returncode != 0:
                error_msg = clone_result.stderr.strip()
                if 'Authentication failed' in error_msg or 'Permission denied' in error_msg:
                    return "❌ Authentication failed. Please check your SSH keys or credentials for the repository."
                elif 'Repository not found' in error_msg:
                    return "❌ Repository not found. Please check the URL and ensure the repository exists and is accessible."
                elif 'timeout' in error_msg.lower():
                    return "❌ Clone operation timed out. The repository might be too large or the network connection is slow."
                else:
                    return f"❌ Failed to clone repository: {error_msg}"

            print("✅ Repository cloned successfully")

            # Change to the cloned directory
            orig_cwd = os.getcwd()
            os.chdir(temp_dir)

            try:
                # Create and checkout new branch
                print(f"🌿 Creating new branch: {branch_name}")
                branch_result = subprocess.run(
                    ['git', 'checkout', '-b', branch_name],
                    capture_output=True,
                    text=True,
                    env=env
                )

                print(f"Branch creation return code: {branch_result.returncode}")
                if branch_result.stderr:
                    print(f"Branch stderr: {branch_result.stderr}")

                if branch_result.returncode != 0:
                    # Check if branch already exists
                    if 'already exists' in branch_result.stderr:
                        return f"❌ Branch '{branch_name}' already exists. Please choose a different branch name."
                    return f"❌ Failed to create branch: {branch_result.stderr}"

                print("✅ Branch created successfully")

                # Copy output files to the repository
                print("📋 Copying generated files to repository...")
                copied_files = []
                for item in os.listdir(output_dir):
                    src_path = os.path.join(output_dir, item)
                    dst_path = os.path.join(temp_dir, item)

                    if os.path.isdir(src_path):
                        if os.path.exists(dst_path):
                            shutil.rmtree(dst_path)
                        shutil.copytree(src_path, dst_path)
                        copied_files.append(f"dir: {item}")
                    else:
                        shutil.copy2(src_path, dst_path)
                        copied_files.append(f"file: {item}")

                print(f"✅ Copied {len(copied_files)} items: {', '.join(copied_files[:5])}{'...' if len(copied_files) > 5 else ''}")

                # Add all files
                print("➕ Adding files to git...")
                add_result = subprocess.run(
                    ['git', 'add', '.'],
                    capture_output=True,
                    text=True,
                    env=env
                )

                print(f"Add return code: {add_result.returncode}")
                if add_result.stderr:
                    print(f"Add stderr: {add_result.stderr}")

                if add_result.returncode != 0:
                    return f"❌ Failed to add files: {add_result.stderr}"

                print("✅ Files added to git")

                # Check if there are changes to commit
                status_result = subprocess.run(
                    ['git', 'status', '--porcelain'],
                    capture_output=True,
                    text=True,
                    env=env
                )

                print(f"Status check: {len(status_result.stdout.strip())} changes detected")

                if not status_result.stdout.strip():
                    return "ℹ️ No changes to commit (output directory might be empty)"

                # Commit the changes
                commit_message = f"Add generated code - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                print(f"💾 Committing changes: {commit_message}")
                commit_result = subprocess.run(
                    ['git', 'commit', '-m', commit_message],
                    capture_output=True,
                    text=True,
                    env=env
                )

                print(f"Commit return code: {commit_result.returncode}")
                if commit_result.stderr:
                    print(f"Commit stderr: {commit_result.stderr}")

                if commit_result.returncode != 0:
                    return f"❌ Failed to commit: {commit_result.stderr}"

                print("✅ Changes committed")

                # Push the branch
                print(f"🚀 Pushing branch to remote: {branch_name}")
                push_result = subprocess.run(
                    ['git', 'push', '-u', 'origin', branch_name],
                    capture_output=True,
                    text=True,
                    env=env
                )

                print(f"Push return code: {push_result.returncode}")
                if push_result.stdout:
                    print(f"Push stdout: {push_result.stdout}")
                if push_result.stderr:
                    print(f"Push stderr: {push_result.stderr}")

                if push_result.returncode != 0:
                    error_msg = push_result.stderr.strip()
                    if 'Authentication failed' in error_msg or 'Permission denied' in error_msg:
                        return "❌ Push failed due to authentication. Please check your SSH keys or credentials."
                    elif 'non-fast-forward' in error_msg:
                        return "❌ Push failed due to conflicts. The remote branch might have been modified."
                    else:
                        return f"❌ Failed to push: {error_msg}"

                print("✅ Branch pushed successfully")

                # Get the repository URL for display
                remote_url = repo_url
                if remote_url.startswith('git@'):
                    # Convert SSH URL to HTTPS for display
                    remote_url = remote_url.replace('git@', 'https://').replace(':', '/').replace('.git', '')

                return f"✅ Successfully pushed to {remote_url} on branch '{branch_name}'"

            finally:
                os.chdir(orig_cwd)

    except subprocess.TimeoutExpired:
        return "❌ Git operation timed out. Try again or check your network connection."
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return f"❌ Error pushing to git: {str(e)}"


def _run_kickoff_legacy(requirements: str, module_name: str, class_name: str, llm_model: str = None):
    """Run the crew with provided inputs, zip the `output` folder and return status + zip path."""
    # Determine engineering_team root directory (one level above src)
    package_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    # Keep outputs inside the engineering_team root directory
    output_dir = os.path.join(package_root, 'output')
    os.makedirs(output_dir, exist_ok=True)

    inputs = {
        'requirements': requirements,
        'module_name': module_name,
        'class_name': class_name,
    }

    # Before running, ensure required LLM support is available (e.g., LiteLLM for Groq)
    from crewai.llm import LITELLM_AVAILABLE
    
    # Check if selected LLM is Groq or if config uses Groq
    using_groq = (llm_model and 'groq/' in llm_model) or (not llm_model)
    
    if using_groq and not LITELLM_AVAILABLE:
        raise RuntimeError(
            'Groq models are configured but LiteLLM (litellm) is not installed.\n'
            'Install litellm (pip install litellm) and set GROQ_API_KEY in environment or .env.\n'
            'See engineering_team/GROQ_README.md for details.'
        )

    # Change cwd to package root so relative paths in configs work as before
    orig_cwd = os.getcwd()
    os.chdir(package_root)

    # Clear previous outputs so each run starts fresh
    def _clear_output_dir(path: str):
        import shutil
        for entry in os.listdir(path):
            full = os.path.join(path, entry)
            try:
                if os.path.isfile(full) or os.path.islink(full):
                    os.remove(full)
                elif os.path.isdir(full):
                    shutil.rmtree(full)
            except Exception:
                # Ignore cleanup errors
                pass

    _clear_output_dir(output_dir)

    # Ensure generated code in output/ is importable by tests and other tasks
    import sys
    if output_dir not in sys.path:
        sys.path.insert(0, output_dir)
    
    try:
        @exponential_backoff_retry(max_retries=3, initial_delay=2)
        def execute_crew_with_retry():
            team = EngineeringTeam()
            # Set LLM override if provided - MUST be done before accessing agents
            if llm_model:
                print(f"🔧 Setting LLM override: {llm_model}")
                team.set_llm_override(llm_model)
            else:
                print("⚠️  No LLM override provided, using config defaults")
            return team.crew().kickoff(inputs=inputs)
        
        result = execute_crew_with_retry()
        print(f"✅ Crew completed successfully: {result}")
    except Exception as e:
        error_msg = f"❌ Crew execution failed: {str(e)}"
        print(error_msg)
        os.chdir(orig_cwd)
        return error_msg, None
    finally:
        os.chdir(orig_cwd)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    zip_name = f'run_{timestamp}.zip'
    zip_path = os.path.join(output_dir, zip_name)

    _zip_output(output_dir, zip_path)

    status = f'✅ Done — output zipped'
    return status, zip_path


def run_kickoff(
    requirements: str,
    module_name: str,
    class_name: str,
    llm_provider: str = None,
    llm_model: str = None,
):
    """Run iterative workflow with provided inputs, then zip output folder."""
    package_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    output_dir = os.path.join(package_root, 'output')
    os.makedirs(output_dir, exist_ok=True)
    agents_yaml_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "config",
        "agents.yaml",
    )

    def _clear_output_dir(path: str):
        import shutil
        for entry in os.listdir(path):
            full = os.path.join(path, entry)
            try:
                if os.path.isfile(full) or os.path.islink(full):
                    os.remove(full)
                elif os.path.isdir(full):
                    shutil.rmtree(full)
            except Exception:
                pass

    _clear_output_dir(output_dir)

    selected_model = (llm_model or "").strip()
    provider = (llm_provider or "").strip()
    provider_models = get_available_models(provider) if provider else []

    # Guard against stale dropdown values and force a model for the chosen provider.
    if provider_models and selected_model not in provider_models:
        selected_model = provider_models[0]

    # Hard-switch all agent models in YAML.
    if selected_model:
        with open(agents_yaml_path, "r", encoding="utf-8") as f:
            original_agents_yaml = f.read()
        rewritten = re.sub(
            r"(?m)^(\s*llm:\s*).*$",
            rf"\1{selected_model}",
            original_agents_yaml,
        )
        with open(agents_yaml_path, "w", encoding="utf-8") as f:
            f.write(rewritten)
        print(f"Hard-switched agents.yaml llm to: {selected_model}")

    try:
        from engineering_team.main import run_workflow

        result = run_workflow(
            requirements_text=requirements,
            module_name_text=module_name,
            class_name_text=class_name,
            llm_model=selected_model or None,
            max_iterations=3,
        )
        print(f"Workflow completed successfully: {result}")
    except Exception as e:
        error_msg = f"Workflow execution failed: {str(e)}"
        print(error_msg)
        return error_msg, None

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    zip_name = f'run_{timestamp}.zip'
    zip_path = os.path.join(output_dir, zip_name)
    _zip_output(output_dir, zip_path)
    return 'Done - output zipped', zip_path


def start_ui(server_name: str = '0.0.0.0', server_port: int = 7860):
    # Try to get the default requirements from main if available
    default_requirements = ''
    try:
        from engineering_team import main as main_mod  # type: ignore
        default_requirements = getattr(main_mod, 'requirements', '')
    except Exception:
        default_requirements = ''

    # Prepare UI and ensure Gradio is allowed to serve files from the output folder
    package_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    output_dir = os.path.join(package_root, 'output')
    os.makedirs(output_dir, exist_ok=True)

    with gr.Blocks(title="Engineering Team Generator") as demo:
        gr.Markdown("## Engineering Team - Generate code from requirements")

        with gr.Row():
            # LEFT COLUMN: Input form and controls
            with gr.Column(scale=1):
                gr.Markdown("### Configuration")
                req = gr.Textbox(label='Requirements', value=default_requirements, lines=12)
                
                with gr.Row():
                    module_name = gr.Textbox(label='Module name', value='accounts.py')
                    class_name = gr.Textbox(label='Class name', value='Account')
                
                # LLM Selection
                gr.Markdown("### LLM Settings")
                llm_provider = gr.Dropdown(
                    label='LLM Provider',
                    choices=["Groq", "OpenAI"],
                    value="Groq",
                    interactive=True
                )
                llm_model = gr.Dropdown(
                    label='LLM Model',
                    choices=get_available_models("Groq"),
                    value="groq/llama-3.3-70b-versatile",
                    interactive=True
                )
                
                # Update model dropdown when provider changes
                def update_models(provider):
                    models = get_available_models(provider)
                    default_model = models[0] if models else ""
                    return gr.update(choices=models, value=default_model)
                
                llm_provider.change(
                    fn=update_models,
                    inputs=llm_provider,
                    outputs=llm_model
                )

                # Git Repository Settings
                gr.Markdown("### Git Repository (Optional)")
                gr.Markdown("*Tip: Use HTTPS URLs if SSH authentication is problematic*")
                git_repo_url = gr.Textbox(
                    label='Git Repository URL',
                    placeholder='git@github.com:username/repo.git or https://github.com/username/repo.git',
                    value='',
                    lines=1
                )
                git_branch_name = gr.Textbox(
                    label='New Branch Name',
                    placeholder='generated-code-2024-01-23',
                    value=f'generated-code-{datetime.now().strftime("%Y-%m-%d-%H-%M-%S")}',
                    lines=1
                )
                test_git_btn = gr.Button('Test Git Connection', variant='secondary', size='sm')

                status = gr.Textbox(label='Status', interactive=False, value='Ready')
                download = gr.File(label='Download generated output', visible=False)

                create_btn = gr.Button('Create & Run', variant='primary')
                push_git_btn = gr.Button('Push to Git Repo', variant='secondary', visible=False)

            # RIGHT COLUMN: Live preview of generated app
            with gr.Column(scale=1):
                gr.Markdown("### Generated App Preview")
                preview_status = gr.Textbox(label='Preview Status', value='Generated app will appear here after running...', interactive=False)
                preview_html = gr.HTML(
                    value='<div style="text-align: center; padding: 40px; color: #888;"><p>No app generated yet. Click "Create & Run" to generate code.</p></div>'
                )

        # Store process reference for cleanup
        app_process = {'proc': None}

        def on_create(r, m, c, provider, llm):
            try:
                # Stop previous app if running
                if app_process['proc']:
                    try:
                        app_process['proc'].terminate()
                        app_process['proc'].wait(timeout=2)
                    except:
                        pass
                
                # Debug: Print selected LLM
                print(f"🔍 Selected LLM from UI: {llm}")
                
                # Run the crew with selected LLM
                status_text, zip_path = run_kickoff(
                    r,
                    m,
                    c,
                    llm_provider=provider,
                    llm_model=llm
                )
                
                # Check if execution failed (zip_path is None)
                if zip_path is None:
                    preview_msg = f'<div style="text-align: center; padding: 20px; background-color: #ffebee; border-radius: 5px;"><p>⚠ <strong>Error:</strong></p><p style="font-size: 12px; color: #d32f2f;">{status_text}</p></div>'
                    return status_text, gr.update(value=preview_msg), gr.update(visible=False), gr.update(visible=False)
                
                # Check if app.py was generated
                app_py_path = os.path.join(output_dir, 'app.py')
                if os.path.exists(app_py_path):
                    # Find an available port for the generated app
                    available_port = find_available_port(start_port=7861)
                    
                    if available_port is None:
                        preview_msg = '<div style="text-align: center; padding: 20px; background-color: #ffebee; border-radius: 5px;"><p style="font-size: 12px; color: #d32f2f;">Could not find an available port to run the app.</p></div>'
                    else:
                        try:
                            # Modify the app.py to use the available port
                            with open(app_py_path, 'r', encoding='utf-8') as f:
                                app_content = f.read()
                            
                            # Replace demo.launch() with demo.launch(server_port=XXXX, server_name='127.0.0.1', share=False)
                            modified_content = app_content.replace(
                                'demo.launch()',
                                f'demo.launch(server_port={available_port}, server_name="127.0.0.1", share=False)'
                            )
                            
                            with open(app_py_path, 'w', encoding='utf-8') as f:
                                f.write(modified_content)
                            
                            # Build command to run the app
                            python_exe = sys.executable
                            
                            # Capture output to debug issues
                            app_output_log = os.path.join(output_dir, 'app_run.log')
                            with open(app_output_log, 'w') as log_file:
                                app_process['proc'] = subprocess.Popen(
                                    [python_exe, app_py_path],
                                    cwd=output_dir,
                                    stdout=log_file,
                                    stderr=subprocess.STDOUT,
                                    text=True
                                )
                            
                            # Wait for the app to start
                            time.sleep(3)
                            
                            if app_process['proc'].poll() is not None:
                                # Process died, read the error log
                                try:
                                    with open(app_output_log, 'r') as f:
                                        error_log = f.read()
                                    preview_msg = f'<div style="text-align: center; padding: 20px; background-color: #ffebee; border-radius: 5px;"><p style="font-size: 12px; color: #d32f2f;">App Error:</p><p style="font-size: 11px; color: #d32f2f; text-align: left; overflow-x: auto; max-height: 200px; white-space: pre-wrap;"><code>{error_log[:800]}</code></p></div>'
                                except:
                                    preview_msg = '<div style="text-align: center; padding: 20px; background-color: #ffebee; border-radius: 5px;"><p style="font-size: 12px; color: #d32f2f;">App process ended unexpectedly.</p></div>'
                            else:
                                # Process is running, show the port and app URL
                                app_url = f'http://127.0.0.1:{available_port}'
                                preview_msg = f'''<div style="text-align: center; padding: 20px; background-color: #e8f5e9; border-radius: 5px;">
                                    <p>✓ App started successfully!</p>
                                    <p style="font-size: 12px; margin: 10px 0;"><strong>Access the generated app at:</strong></p>
                                    <p style="font-size: 14px; background-color: #fff; padding: 10px; border-radius: 3px; border: 1px solid #4caf50;">
                                        <a href="{app_url}" target="_blank" style="color: #4caf50; text-decoration: none; font-weight: bold;">
                                            {app_url}
                                        </a>
                                    </p>
                                    <p style="font-size: 11px; color: #666; margin-top: 10px;">Click the link above to open the generated app in a new window</p>
                                </div>'''
                        except Exception as e:
                            preview_msg = f'<div style="text-align: center; padding: 20px; background-color: #fff3e0; border-radius: 5px;"><p style="font-size: 12px; color: #d32f2f;">Error: {str(e)}</p></div>'
                else:
                    preview_msg = '<div style="text-align: center; padding: 20px; background-color: #fff3e0; border-radius: 5px;"><p>⚠ App preview not available</p></div>'
                
                return status_text, gr.update(value=preview_msg), gr.update(value=zip_path, visible=True), gr.update(visible=True)
            
            except Exception as e:
                error_msg = f"Error: {str(e)}"
                error_html = f'<div style="text-align: center; padding: 20px; background-color: #ffebee; border-radius: 5px;"><p style="color: #d32f2f;">Error: {str(e)}</p></div>'
                return error_msg, gr.update(value=error_html), gr.update(visible=False), gr.update(visible=False)

        def on_test_git(repo_url):
            """Test git repository connection"""
            if not repo_url or not repo_url.strip():
                return "❌ Please enter a git repository URL to test"

            try:
                import subprocess
                import tempfile
                import shutil
                import os

                repo_url = repo_url.strip()

                # Basic validation
                if not (repo_url.startswith('git@') or repo_url.startswith('https://') or repo_url.startswith('http://')):
                    return "❌ Invalid git repository URL format"

                # Check git availability
                if not shutil.which('git'):
                    return "❌ Git is not installed"

                print(f"🔍 Testing git connection to: {repo_url}")

                # For SSH URLs, we need to handle host key verification
                env = os.environ.copy()
                if repo_url.startswith('git@'):
                    # Extract hostname from SSH URL (e.g., git@github.com:user/repo.git -> github.com)
                    hostname = repo_url.split('@')[1].split(':')[0]
                    print(f"🌐 SSH hostname detected: {hostname}")

                    # Try to add host key to known_hosts if missing
                    try:
                        # Check if host key exists
                        keyscan_result = subprocess.run(
                            ['ssh-keyscan', '-H', hostname],
                            capture_output=True,
                            text=True,
                            timeout=10
                        )

                        if keyscan_result.returncode == 0 and keyscan_result.stdout.strip():
                            # Add to known_hosts
                            known_hosts_path = os.path.expanduser('~/.ssh/known_hosts')
                            os.makedirs(os.path.dirname(known_hosts_path), exist_ok=True)

                            with open(known_hosts_path, 'a') as f:
                                f.write(keyscan_result.stdout)

                            print(f"✅ Added {hostname} host key to known_hosts")
                        else:
                            print(f"⚠️ Could not retrieve host key for {hostname}")
                    except Exception as e:
                        print(f"⚠️ Host key setup failed: {str(e)}")

                    # Set SSH to skip host key verification for this test
                    env['GIT_SSH_COMMAND'] = 'ssh -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'

                # Test connection
                if repo_url.startswith('git@'):
                    # For SSH, test with git ls-remote
                    test_result = subprocess.run(
                        ['git', 'ls-remote', repo_url, 'HEAD'],
                        capture_output=True,
                        text=True,
                        timeout=30,
                        env=env
                    )
                else:
                    # For HTTPS, test with git ls-remote
                    test_result = subprocess.run(
                        ['git', 'ls-remote', repo_url, 'HEAD'],
                        capture_output=True,
                        text=True,
                        timeout=30
                    )

                print(f"Test result code: {test_result.returncode}")
                if test_result.stdout:
                    print(f"Test stdout: {test_result.stdout[:200]}...")
                if test_result.stderr:
                    print(f"Test stderr: {test_result.stderr[:200]}...")

                if test_result.returncode == 0:
                    return "✅ Git repository is accessible and authentication is working"
                else:
                    error_msg = test_result.stderr.strip()
                    if 'Authentication failed' in error_msg or 'Permission denied' in error_msg:
                        return "❌ Authentication failed. Check your SSH keys or credentials"
                    elif 'Could not resolve hostname' in error_msg:
                        return "❌ Could not resolve repository hostname. Check the URL"
                    elif 'Repository not found' in error_msg:
                        return "❌ Repository not found. Check the URL and permissions"
                    elif 'host key verification failed' in error_msg.lower():
                        return "❌ Host key verification failed. Try using HTTPS URL instead: https://github.com/username/repo.git (or the system will attempt to add the host key automatically during push)"
                    elif 'timeout' in error_msg.lower():
                        return "❌ Connection timed out. Check your internet connection"
                    else:
                        return f"❌ Connection test failed: {error_msg[:100]}..."

            except subprocess.TimeoutExpired:
                return "❌ Connection test timed out"
            except Exception as e:
                return f"❌ Test failed: {str(e)}"

        def on_push_git(repo_url, branch_name):
            """Handle pushing to git repository"""
            if not repo_url or not repo_url.strip():
                return "❌ Please enter a git repository URL"

            package_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            output_dir = os.path.join(package_root, 'output')

            if not os.path.exists(output_dir):
                return "❌ Output directory does not exist. Please generate code first."

            if not os.listdir(output_dir):
                return "❌ No generated files found to push. Please generate code first."

            # Check git configuration
            try:
                import subprocess
                config_result = subprocess.run(['git', 'config', '--list'], capture_output=True, text=True, timeout=10)
                if config_result.returncode != 0:
                    return "❌ Git is not properly configured. Please run 'git config --global user.name \"Your Name\"' and 'git config --global user.email \"your.email@example.com\"'"

                # Check if user.name and user.email are set
                config_output = config_result.stdout
                if 'user.name=' not in config_output or 'user.email=' not in config_output:
                    return "❌ Git user configuration missing. Please set your git username and email:\n   git config --global user.name \"Your Name\"\n   git config --global user.email \"your.email@example.com\""
            except Exception as e:
                return f"❌ Git configuration check failed: {str(e)}"

            result = push_to_git_repo(output_dir, repo_url, branch_name)
            return result

        create_btn.click(
            on_create, 
            inputs=[req, module_name, class_name, llm_provider, llm_model], 
            outputs=[status, preview_html, download, push_git_btn]
        )

        push_git_btn.click(
            on_push_git,
            inputs=[git_repo_url, git_branch_name],
            outputs=[status]
        )

        test_git_btn.click(
            on_test_git,
            inputs=[git_repo_url],
            outputs=[status]
        )

    # Launch Gradio using the previous default behavior
    # Use the dynamically calculated output_dir path
    demo.launch(
        server_name="127.0.0.1", 
        server_port=None, 
        share=False,
        allowed_paths=[os.path.abspath(output_dir)]
    )
