import os
from git import Repo, InvalidGitRepositoryError
from dotenv import load_dotenv
from datetime import datetime

def gitpush(repo_url):
    """
    Push the code in the output folder to a GitHub repository.
    
    Args:
        repo_url (str): The GitHub repository URL (e.g., 'https://github.com/yourusername/yourrepo.git')
    """
    # ---------- ENV ----------
    load_dotenv()
    GITHUB_TOKEN = os.getenv("GITHUB_TOKEN")
    
    if not GITHUB_TOKEN:
        raise ValueError("GITHUB_TOKEN not found in environment variables")
    
    # Construct authenticated URL
    auth_url = repo_url.replace("https://", f"https://{GITHUB_TOKEN}@")
    
    FOLDER_PATH = os.path.join(
        os.getcwd(),
        "engineering-team-mcp",
        "engineering_team",
        "output"
    )
    
    print("Target Folder:", FOLDER_PATH)
    
    # ---------- MAIN ----------
    
    try:
        repo = Repo(FOLDER_PATH)
        print("✅ Existing Git repository found")
    except InvalidGitRepositoryError:
        print("⚠️ No Git repository found in output folder. Skipping Git push.")
        return
    
    # Check for origin remote
    try:
        origin = repo.remote(name="origin")
    except ValueError:
        print("⚠️ No 'origin' remote found. Creating remote...")
        origin = repo.create_remote("origin", auth_url)
    
    # ---------- CREATE NEW BRANCH ----------
    branch_name = "auto-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    
    repo.git.checkout("-b", branch_name)
    
    # ---------- STAGE FILES ----------
    repo.git.add(all=True)
    
    # ---------- COMMIT (ONLY IF NEEDED) ----------
    repo.index.commit(f"Auto commit by CrewAI | {branch_name}")
    
    # ---------- PUSH ----------
    origin = repo.remote(name="origin")
    origin.push(branch_name)
    
    print(f"🚀 Pushed branch '{branch_name}' to GitHub")