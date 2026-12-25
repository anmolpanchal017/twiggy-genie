from contextlib import asynccontextmanager
import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

class ToolError(Exception): pass

@asynccontextmanager
async def connection(base,token):
    async with httpx.AsyncClient(headers={'Authorization':'Bearer '+token},trust_env=False,timeout=45) as http:
        async with streamable_http_client(base.rstrip('/')+'/mcp',http_client=http) as (read,write,_):
            async with ClientSession(read,write) as session:
                await session.initialize()
                yield session

async def call(session,name,**args):
    result=await session.call_tool(name,args)
    if result.isError:
        raise ToolError(result.content[0].text)
    if result.structuredContent is None:
        raise ToolError("Missing structured response")
    return result.structuredContent
