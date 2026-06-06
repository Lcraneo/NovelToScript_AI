"""Test scene breakdown with DeepSeek API."""
import os
import asyncio
import json
from openai import AsyncOpenAI
from pydantic import BaseModel, Field
from typing import Literal, Optional

# Set API key
os.environ["DEEPSEEK_API_KEY"] = "sk-3d02a334c06845f1a90ccc9b7dceb94b"


class SceneBreakdown(BaseModel):
    """LLM structured output for scene breakdown (Stage 4)."""
    scene_number: int = Field(..., ge=1)
    heading_text: str = Field("", description="Proposed slug line")
    setting_name: str = Field("", description="Location name for dedup matching")
    characters_present_names: list[str] = Field(default_factory=list)
    summary: str = Field("", description="What happens in this scene")


class SceneBreakdownList(BaseModel):
    """Wrapper model for LLM to return multiple scene breakdowns."""
    scenes: list[SceneBreakdown] = Field(default_factory=list)


async def test_scene_breakdown():
    api_key = os.environ.get("DEEPSEEK_API_KEY")
    client = AsyncOpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    
    # Test chapter text
    chapter_text = """
第一章 开始

李明走进咖啡馆，环顾四周。阳光透过落地窗洒进来，照在木质地板上。

"这里有人吗？"他问道。

一个年轻女子抬起头，"没有，请坐。"

李明坐下，点了一杯咖啡。他们开始聊天，谈论着各自的工作和生活。

第二章 相遇

第二天，李明再次来到咖啡馆。这次他看到了那个女子正在看书。

"你好，还记得我吗？"他问道。

女子微笑着点点头，"当然，昨天我们聊得很开心。"

他们一起度过了美好的下午，分享着彼此的故事。

第三章 告别

一周后，李明来到咖啡馆告别。

"我要去另一个城市工作了，"他说道。

女子眼中闪过一丝不舍，"我们会再见的，对吗？"

"一定会的，"李明坚定地回答。
"""
    
    system_prompt = """You are a screenwriter analyzing a novel chapter to identify scene boundaries.

A scene is a continuous unit of action in one location at one time. Your task is to:
1. Identify where each scene starts and ends
2. Propose a slug line (INT./EXT. LOCATION - TIME OF DAY)
3. List which characters are present in each scene
4. Provide a brief summary of what happens

IMPORTANT GUIDELINES:
- A new scene begins when: location changes, time jumps significantly, OR a new dramatic unit starts
- Slug lines should follow standard format: "INT./EXT. LOCATION - TIME OF DAY"
- Include all characters who speak or are described as present
- Scenes should be meaningful narrative units — don't split mid-conversation
- Typically a chapter has 2-8 scenes

Output your findings as structured JSON matching the schema."""
    
    user_prompt = f"""Chapter 1: 测试章节

Known characters: 李明, 女子
Known settings: 咖啡馆

Below is the chapter text. Break it into scenes.

---
{chapter_text}
---
"""
    
    # Create tool definition
    tool = {
        "name": "SceneBreakdownList",
        "description": "Wrapper model for LLM to return multiple scene breakdowns",
        "input_schema": {
            "type": "object",
            "properties": {
                "scenes": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "scene_number": {"type": "integer", "minimum": 1},
                            "heading_text": {"type": "string", "description": "Proposed slug line"},
                            "setting_name": {"type": "string", "description": "Location name for dedup matching"},
                            "characters_present_names": {"type": "array", "items": {"type": "string"}},
                            "summary": {"type": "string", "description": "What happens in this scene"}
                        },
                        "required": ["scene_number"]
                    }
                }
            },
            "required": ["scenes"]
        }
    }
    
    try:
        print("Calling DeepSeek API...")
        response = await client.chat.completions.create(
            model="deepseek-chat",
            temperature=0.3,
            max_tokens=4096,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            tools=[tool],
            tool_choice={"type": "function", "function": {"name": "SceneBreakdownList"}},
        )
        
        print(f"Response received!")
        choice = response.choices[0]
        
        if choice.message.tool_calls:
            tool_call = choice.message.tool_calls[0]
            tool_input = json.loads(tool_call.function.arguments)
            print(f"Tool input: {json.dumps(tool_input, indent=2, ensure_ascii=False)}")
            
            # Validate with Pydantic
            result = SceneBreakdownList.model_validate(tool_input)
            print(f"Validated! Found {len(result.scenes)} scenes:")
            for scene in result.scenes:
                print(f"  Scene {scene.scene_number}: {scene.heading_text} - {scene.summary}")
        else:
            print("No tool call found in response")
            if choice.message.content:
                print(f"Content: {choice.message.content}")
                
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(test_scene_breakdown())
