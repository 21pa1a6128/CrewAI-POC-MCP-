Switching agents to Groq Llama

What I changed
- Updated `src/engineering_team/config/agents.yaml` so each agent now uses `groq/llama-3.3-70b-versatile` instead of `openai/gpt-4o-mini`.

How to configure your environment
1) Set your Groq API key (replace YOUR_KEY):
   - PowerShell:
     $env:GROQ_API_KEY = 'YOUR_KEY'
   - Or add to `engineering_team/.env`:
     GROQ_API_KEY=YOUR_KEY

2) (Optional) If using a custom Groq endpoint, set:
   GROQ_API_URL=https://api.groq.example

3) (Optional) Configure a fallback LLM for when Groq rate limits are hit:
   - Set FALLBACK_LLM environment variable to another model like `gpt-4o-mini` or `claude-3-haiku`
   - Example: FALLBACK_LLM=gpt-4o-mini
   - If not set, defaults to `gpt-4o-mini`

4) Ensure the `groq` Python client is installed in your environment. You already have support libraries installed, but if not:
   pip install groq

Rate Limit Handling
- The system automatically handles Groq rate limits with exponential backoff
- When rate limits are detected, it waits for the API-suggested time (parsed from error messages)
- If rate limits persist, it automatically switches to the configured fallback LLM
- Maximum retry attempts: 5 at crew level, 3 at agent level
- Maximum wait time: 15 minutes per retry attempt

Git Repository Integration
- After code generation, you can push the output folder to a git repository
- Enter your git repository URL (SSH or HTTPS format) in the UI
- Creates a new branch with a timestamp-based name (or custom name)
- Automatically commits all generated files with a descriptive commit message
- Requires git to be installed and configured on your system
- For SSH URLs: Ensure your SSH key is configured and added to the repository
- For HTTPS URLs: You may need to configure git credentials or use a personal access token

Git Troubleshooting:
- **"Git is not installed"**: Install Git from https://git-scm.com/
- **"Git user configuration missing"**: Run these commands:
  ```
  git config --global user.name "Your Name"
  git config --global user.email "your.email@example.com"
  ```
- **"Authentication failed"**: 
  - For SSH: Ensure your SSH key is added to ssh-agent and uploaded to GitHub/GitLab
  - For HTTPS: Use a personal access token as your password
- **"Host key verification failed"**: The SSH host key is not recognized. The system will automatically try to add it, but you can also:
  - Run: `ssh-keyscan -H github.com >> ~/.ssh/known_hosts`
  - Or use HTTPS URLs instead of SSH
- **"Repository not found"**: Check the URL spelling and ensure you have access
- **Test Connection**: Use the "Test Git Connection" button to verify access before pushing

SSH Setup (for git@github.com URLs):
1. Generate SSH key if you don't have one: `ssh-keygen -t ed25519 -C "your_email@example.com"`
2. Add to ssh-agent: `ssh-add ~/.ssh/id_ed25519`
3. Copy public key to GitHub: `cat ~/.ssh/id_ed25519.pub`
4. Test connection: `ssh -T git@github.com`

Quick Git Setup Test:
Run this in PowerShell to test your git setup:
```powershell
# Check git installation
git --version

# Check git configuration
git config --list | findstr user

# Test SSH connection to GitHub
ssh -T git@github.com

# Test HTTPS connection
git ls-remote https://github.com/octocat/Hello-World.git
```

Notes & alternatives
- Groq has a daily token limit (100,000 tokens on free tier). Monitor usage at https://console.groq.com/
- If you want a fully local, offline option (no external API keys), you can use a local runtime like Ollama and point agents to a local `ollama` model (we have `ollama` dependencies present). To use Ollama instead, change `llm: groq/llama-3.3-70b-versatile` to an appropriate Ollama model identifier (eg `ollama/llama2`) and ensure Ollama is installed and running locally.

Testing
- After setting the environment variable, run the CLI once (or via the UI) and watch logs for successful Groq requests.
- If you hit errors, set `CREWAI_TRACING_ENABLED=true` in `.env` or enable tracing to see provider interaction logs.

Reverting
- To revert to OpenAI, change the `llm` fields in `config/agents.yaml` back to `openai/gpt-4o-mini` and restore `OPENAI_API_KEY` in environment.
