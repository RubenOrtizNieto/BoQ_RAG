from config.settings import (
    AZURE_OPENAI_DEPLOYMENT,
    AZURE_OPENAI_DEPLOYMENT_FAST,
    AZURE_OPENAI_DEPLOYMENT_REASONING
)

def get_model_deployment(task_type: str) -> str:
    """
    Returns the appropriate Azure OpenAI deployment name based on the task type.
    
    Args:
        task_type: The type of task ("extraction", "mapping", "analysis", "fast", "reasoning")
        
    Returns:
        The deployment name string.
    """
    task = task_type.lower()
    
    if task in ["extraction", "fast", "summary", "simple"]:
        return AZURE_OPENAI_DEPLOYMENT_FAST
    
    if task in ["mapping", "reasoning", "complex", "analysis"]:
        return AZURE_OPENAI_DEPLOYMENT_REASONING
        
    # Default to the main deployment if unsure
    return AZURE_OPENAI_DEPLOYMENT
