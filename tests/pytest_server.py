"""This module provides tests for the server setup: the tool list and its documentation.

The following test cases are included:
    - test_success_every_tool_is_prefixed_and_read_only
    - test_success_readme_tool_table_matches_the_served_tools
    - test_success_the_notice_rule_is_in_every_tool_prompt_and_the_guide
"""

import re
from pathlib import Path


async def test_success_every_tool_is_prefixed_and_read_only(client) -> None:
    """"""
    tools = {tool.name: tool for tool in (await client.list_tools()).tools}
    assert len(tools) == 12 and all(name.startswith("ct_") for name in tools)
    assert all(tool.annotations.read_only_hint and not tool.annotations.destructive_hint for tool in tools.values())
    assert all(tool.output_schema is None for tool in tools.values())


async def test_success_readme_tool_table_matches_the_served_tools(client) -> None:
    """"""
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    tools_section = readme.split("## Tools", 1)[1].split("## Prompts and resources", 1)[0]
    documented = set(re.findall(r"^\| `(ct_\w+)` \|", tools_section, re.MULTILINE))
    served = {tool.name for tool in (await client.list_tools()).tools}
    assert documented == served


async def test_success_the_notice_rule_is_in_every_tool_prompt_and_the_guide(client) -> None:
    """The «show this line, never drop it» rule is stated in every tool description, prompt and the guide."""
    from cinematicket_mcp.services.table import RULE, SIGNATURE

    tools = (await client.list_tools()).tools
    assert tools and all(RULE in (tool.description or "") for tool in tools)
    for prompt in (await client.list_prompts()).prompts:
        arguments = {argument.name: "x" for argument in prompt.arguments or [] if argument.required}
        assert RULE in (await client.get_prompt(prompt.name, arguments)).messages[0].content.text
    assert SIGNATURE in (await client.read_resource("cinematicket://guide")).contents[0].text
