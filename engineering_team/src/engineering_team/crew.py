from crewai import Agent, Crew, Process, Task, LLM
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List, Optional
import os
import time
import re
from functools import wraps


def rate_limit_retry(max_retries=3, initial_delay=2):
    """Decorator for handling rate limits at the agent level"""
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

                        # Try to extract wait time from error message
                        wait_time_match = re.search(r'try again in ([\d.]+)s', error_msg, re.IGNORECASE)
                        if wait_time_match:
                            wait_seconds = float(wait_time_match.group(1))
                            delay = min(wait_seconds + 1, 900)  # Add 1s buffer, max 15 minutes
                            wait_minutes = int(delay // 60)
                            wait_secs = int(delay % 60)
                            print(f"⏳ Agent rate limit detected. API suggests waiting {wait_minutes}m {wait_secs}s. Retrying in {delay:.1f}s (attempt {retry_count}/{max_retries})...")
                        else:
                            print(f"⏳ Agent rate limit detected. Retrying in {delay}s (attempt {retry_count}/{max_retries})...")
                            delay = min(delay * 2, 900)  # Exponential backoff, max 15 minutes

                        if retry_count >= max_retries:
                            print(f"❌ Agent rate limit retries exhausted. Consider switching to a different LLM provider.")
                            raise

                        time.sleep(delay)
                    else:
                        raise

        return wrapper
    return decorator


@CrewBase
class EngineeringTeam():
    """EngineeringTeam crew"""

    agents_config = 'config/agents.yaml'
    tasks_config = 'config/tasks.yaml'
    _llm_override: Optional[str] = None
    _fallback_llm: str = os.getenv("FALLBACK_LLM", "openai/gpt-4o-mini")  # Fallback model when Groq rate limits are hit

    def set_llm_override(self, llm_model: Optional[str]):
        """Set the LLM model to override for all agents"""
        self._llm_override = llm_model
        if llm_model:
            print(f"🔧 LLM Override set to: {llm_model}")

    def set_fallback_llm(self, fallback_llm: str):
        """Set the fallback LLM model for when primary LLM hits rate limits"""
        self._fallback_llm = fallback_llm
        print(f"🔧 Fallback LLM set to: {fallback_llm}")

    def _get_agent_config(self, agent_name: str) -> dict:
        """Get agent config with LLM override applied"""
        config = self.agents_config[agent_name].copy()
        if self._llm_override:
            config['llm'] = self._llm_override
            print(f"  ✓ Overriding LLM for {agent_name} to: {self._llm_override}")
        return config

    def _create_agent_with_fallback(self, agent_name: str, **agent_kwargs) -> Agent:
        """Create an agent with automatic fallback to alternative LLM on rate limits"""
        try:
            agent_config = self._get_agent_config(agent_name)
            return Agent(
                config=agent_config,
                verbose=True,
                max_retry_limit=3,  # Reduced from 5, let our decorator handle it
                **agent_kwargs
            )
        except Exception as e:
            if 'rate_limit' in str(e).lower() or 'RateLimitError' in str(type(e).__name__):
                print(f"⚠️  Rate limit detected for {agent_name}, switching to fallback LLM: {self._fallback_llm}")
                # Create agent with fallback LLM
                agent_config = self.agents_config[agent_name].copy()
                agent_config['llm'] = self._fallback_llm
                return Agent(
                    config=agent_config,
                    verbose=True,
                    max_retry_limit=3,
                    **agent_kwargs
                )
            else:
                raise

    @agent
    def engineering_lead(self) -> Agent:
        return self._create_agent_with_fallback('engineering_lead')

    @agent
    def backend_engineer(self) -> Agent:
        return self._create_agent_with_fallback('backend_engineer', allow_code_execution=False)
    
    @agent
    def frontend_engineer(self) -> Agent:
        return self._create_agent_with_fallback('frontend_engineer')
    
    @agent
    def test_engineer(self) -> Agent:
        return self._create_agent_with_fallback('test_engineer', allow_code_execution=False)

    @agent
    def code_reviewer(self) -> Agent:
        return self._create_agent_with_fallback('code_reviewer')

    @task
    def design_task(self) -> Task:
        config = self.tasks_config['design_task'].copy()
        config.pop('agent', None)
        config.pop('context', None)
        return Task(
            config=config,
            agent=self.engineering_lead(),
        )

    @task
    def code_task(self) -> Task:
        config = self.tasks_config['code_task'].copy()
        config.pop('agent', None)
        config.pop('context', None)
        return Task(
            config=config,
            agent=self.backend_engineer(),
        )

    @task
    def code_review_task(self) -> Task:
        config = self.tasks_config['code_review_task'].copy()
        config.pop('agent', None)
        config.pop('context', None)
        return Task(
            config=config,
            agent=self.code_reviewer(),
        )

    @task
    def frontend_task(self) -> Task:
        config = self.tasks_config['frontend_task'].copy()
        config.pop('agent', None)
        config.pop('context', None)
        return Task(
            config=config,
            agent=self.frontend_engineer(),
        )

    @task
    def test_task(self) -> Task:
        config = self.tasks_config['test_task'].copy()
        config.pop('agent', None)
        config.pop('context', None)
        return Task(
            config=config,
            agent=self.test_engineer(),
        )   

    @crew
    def crew(self) -> Crew:
        """Creates the research crew"""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )
