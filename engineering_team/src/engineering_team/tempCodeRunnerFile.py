import os
import zipfile
from datetime import datetime
import gradio as gr

from engineering_team.crew import EngineeringTeam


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


def run_kickoff(requirements: str, module_name: str, class_name: str):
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
        EngineeringTeam().crew().kickoff(inputs=inputs)
    finally:
        os.chdir(orig_cwd)

    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    zip_name = f'run_{timestamp}.zip'
    zip_path = os.path.join(output_dir, zip_name)

    _zip_output(output_dir, zip_path)

    status = f'Done — output zipped to {zip_path}'
    return status, zip_path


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
            req = gr.Textbox(label='Requirements', value=default_requirements, lines=12)
        with gr.Row():
            module_name = gr.Textbox(label='Module name', value='accounts.py')
            class_name = gr.Textbox(label='Class name', value='Account')

        status = gr.Textbox(label='Status', interactive=False, value='Ready')
        download = gr.File(label='Download generated output', visible=False)

        def on_create(r, m, c):
            status_text, zip_path = run_kickoff(r, m, c)
            return status_text, gr.update(value=zip_path, visible=True)

        create_btn = gr.Button('Create & Run', variant='primary')
        create_btn.click(on_create, inputs=[req, module_name, class_name], outputs=[status, download])

    # Launch Gradio using the previous default behavior
    demo.launch(server_name="127.0.0.1", server_port=None, share=False,allowed_paths=[
        "C:\\Users\\manoj.kadali\\Python Projects\\CrewAI-POC\\engineering-team-mcp\\engineering_team\\output"
    ])
