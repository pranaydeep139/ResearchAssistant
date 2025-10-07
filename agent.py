import requests
from bs4 import BeautifulSoup
import google.generativeai as genai
import os
from serpapi import GoogleSearch
import json
import re
import time # For simulating work/delays sometimes
from dotenv import load_dotenv

load_dotenv()

# --- Configuration ---
# Ensure your Gemini API key and SerpApi key are set as environment variables.
# You can set them like this:
# os.environ["GEMINI_API_KEY"] = "YOUR_GEMINI_API_KEY"
# os.environ["SERPAPI_API_KEY"] = "YOUR_SERPAPI_API_KEY"
genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

# Use Gemini 2.5 Flash Lite for its stronger reasoning capabilities
MODEL_NAME = "gemini-2.5-flash-lite"

# --- Define the Tools ---

def serpapi_google_search(query: str, num_results: int = 5) -> list[dict]:
    """
    Performs a Google search using SerpApi and returns a list of top organic results.
    """
    print(f"🔍 SERPAPI_SEARCH: Starting search for query: '{query}' (requesting {num_results} results)")
    
    # Ensure num_results is an integer
    num_results = int(num_results)
    
    try:
        params = {
            "q": query,
            "api_key": os.getenv("SERPAPI_API_KEY"),
            "num": num_results,
            "engine": "google"  # Explicitly specify the search engine
        }
        
        # Debug: Check if API key exists
        api_key = os.getenv("SERPAPI_API_KEY")
        if not api_key:
            print(f"❌ SERPAPI_SEARCH: No API key found!")
            return [{"error": "SERPAPI_API_KEY environment variable not set"}]
        else:
            print(f"🔍 SERPAPI_SEARCH: Using API key (first 8 chars): {api_key[:8]}...")
        
        search = GoogleSearch(params)
        print(f"🔍 SERPAPI_SEARCH: API request sent to SerpApi with params: {params}")
        results = search.get_dict()
        print(f"🔍 SERPAPI_SEARCH: Received results from SerpApi")
        
        # Debug: Print the full response structure
        print(f"🔍 SERPAPI_SEARCH: Response keys: {list(results.keys())}")
        if "error" in results:
            print(f"❌ SERPAPI_SEARCH: API returned error: {results['error']}")
            return [{"error": f"SerpApi error: {results['error']}"}]
        
        organic_results = []
        if "organic_results" in results and results["organic_results"]:
            print(f"🔍 SERPAPI_SEARCH: Found {len(results['organic_results'])} organic results")
            for i, item in enumerate(results["organic_results"]):
                title = item.get("title", "N/A")
                link = item.get("link", "N/A")
                print(f"🔍 SERPAPI_SEARCH: Result {i+1}: {title[:50]}...")
                organic_results.append({
                    "title": title,
                    "link": link,
                    "snippet": item.get("snippet", "N/A")
                })
        else:
            print("🔍 SERPAPI_SEARCH: No organic results found in response")
            # Let's check what other result types are available
            available_keys = [key for key in results.keys() if "results" in key.lower()]
            print(f"🔍 SERPAPI_SEARCH: Available result keys: {available_keys}")
            
            # Try alternative result keys
            alternative_keys = ["results", "organic", "search_results"]
            for alt_key in alternative_keys:
                if alt_key in results and results[alt_key]:
                    print(f"🔍 SERPAPI_SEARCH: Using alternative key '{alt_key}' with {len(results[alt_key])} results")
                    for i, item in enumerate(results[alt_key]):
                        title = item.get("title", item.get("name", "N/A"))
                        link = item.get("link", item.get("url", "N/A"))
                        snippet = item.get("snippet", item.get("description", "N/A"))
                        organic_results.append({
                            "title": title,
                            "link": link,
                            "snippet": snippet
                        })
                    break
        
        if not organic_results:
            print(f"🔍 SERPAPI_SEARCH: No results found. Full response structure:")
            for key, value in results.items():
                print(f"  {key}: {type(value)} - {str(value)[:100]}...")
            return [{"error": f"No search results found for query '{query}'. Response keys: {list(results.keys())}"}]
        
        print(f"🔍 SERPAPI_SEARCH: Returning {len(organic_results)} processed results")
        return organic_results
    except Exception as e:
        print(f"❌ SERPAPI_SEARCH: Error occurred: {str(e)}")
        return [{"error": f"Error performing Google search: {e}"}]

def fetch_article_content(url: str) -> str:
    """
    Fetches the main textual content from a given URL.
    """
    print(f"📄 FETCH_CONTENT: Starting content fetch from: {url}")
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive'
        }
        print(f"📄 FETCH_CONTENT: Sending HTTP request to {url}")
        response = requests.get(url, timeout=30, headers=headers, allow_redirects=True)
        print(f"📄 FETCH_CONTENT: HTTP response status: {response.status_code}")
        response.raise_for_status()

        soup = BeautifulSoup(response.text, 'html.parser')
        print(f"📄 FETCH_CONTENT: BeautifulSoup parsing complete, HTML size: {len(response.text)} chars")

        main_content_selectors = [
            'article', 'main', '.article-body', '.entry-content', '.post-content', 
            '#main-content', '#content', 'div[itemprop="articleBody"]'
        ]
        print(f"📄 FETCH_CONTENT: Attempting to find content using {len(main_content_selectors)} selectors")
        text_content_parts = []
        
        found_main = False
        for selector in main_content_selectors:
            elements = soup.select(selector)
            print(f"📄 FETCH_CONTENT: Selector '{selector}' found {len(elements)} elements")
            if elements:
                for el in elements:
                    text_content_parts.append(el.get_text(separator='\n', strip=True))
                print(f"📄 FETCH_CONTENT: Successfully extracted content using selector '{selector}'")
                found_main = True
                break

        if not found_main:
            paragraphs = soup.find_all('p')
            print(f"📄 FETCH_CONTENT: Main content selectors failed, falling back to {len(paragraphs)} paragraph tags")
            for p in paragraphs:
                text_content_parts.append(p.get_text(strip=True))

        cleaned_text = "\n".join([line for line in text_content_parts if line.strip()])
        print(f"📄 FETCH_CONTENT: Raw text extracted, length: {len(cleaned_text)} chars")
        
        cleaned_lines = []
        for line in cleaned_text.split('\n'):
            line = line.strip()
            if len(line) > 50 and not re.search(r'^(Share|Advertisement|Related Posts|Read More|Subscribe|Login|Comments|Footer|Copyright)', line, re.IGNORECASE):
                cleaned_lines.append(line)
        cleaned_text = "\n".join(cleaned_lines)
        print(f"📄 FETCH_CONTENT: After cleaning, text length: {len(cleaned_text)} chars, lines: {len(cleaned_lines)}")
        
        if not cleaned_text:
            print(f"📄 FETCH_CONTENT: ⚠️  No substantial content extracted from {url}")
            return f"Could not extract substantial text content from URL: {url}."

        final_content = cleaned_text[:20000] # Limit content size
        print(f"📄 FETCH_CONTENT: ✅ Successfully extracted {len(final_content)} chars (truncated from {len(cleaned_text)})")
        return final_content

    except requests.exceptions.Timeout as e:
        print(f"⏱️  FETCH_CONTENT: Timeout error for {url}: {str(e)}")
        return f"Timeout error: The website '{url}' took too long to respond (>30 seconds). This URL may be slow or temporarily unavailable. Please try other sources or refine your search."
    except requests.exceptions.RequestException as e:
        print(f"❌ FETCH_CONTENT: Request error for {url}: {str(e)}")
        return f"Network error fetching '{url}': {e}. This website may be blocking automated requests or may be temporarily unavailable. Try searching for alternative sources."
    except Exception as e:
        print(f"❌ FETCH_CONTENT: Unexpected error for {url}: {str(e)}")
        return f"Unexpected error during content extraction from '{url}': {e}. Please try other sources."

# --- Register the Tools with Gemini ---
tools = [serpapi_google_search, fetch_article_content]

# Initialize model with tools and generation config
print(f"🤖 MODEL: Initializing {MODEL_NAME} with {len(tools)} tools")
generation_config = genai.types.GenerationConfig(
    temperature=0.3,
    top_p=0.9,
    top_k=30
)
model = genai.GenerativeModel(MODEL_NAME, tools=tools, generation_config=generation_config)
print(f"🤖 MODEL: Model initialized with generation config: temp=0.3, top_p=0.9, top_k=30")

# --- Advanced Agentic Logic (Modified to yield updates) ---
def run_autonomous_research_agent(user_question: str, max_turns: int = 30):
    """
    An autonomous agent that plans, iteratively researches, reflects,
    and generates a structured report for a complex user question,
    yielding updates for a web interface.
    """
    print(f"🤖 AGENT: Initializing research agent for question: '{user_question}'")
    print(f"🤖 AGENT: Max turns allowed: {max_turns}")
    yield {"type": "status", "message": f"Agent initiated for question: '{user_question}'"}

    print(f"🤖 AGENT: Starting chat with Gemini model: {MODEL_NAME}")
    chat = model.start_chat(history=[])
    print(f"🤖 AGENT: Chat session started successfully")

    system_instruction_content = f"""
            You are an advanced, autonomous research and reporting agent. Your goal is to answer complex user questions by generating a comprehensive, structured research report. You will achieve this through a multi-phase, iterative process of planning, searching, evaluating, content fetching, synthesizing, reflecting, and self-correcting.

            **CRITICAL INSTRUCTION: You MUST use web search tools to find current information. Do NOT answer based on your training data alone. You have serpapi_google_search and fetch_article_content tools available - USE THEM FOR EVERY SUB-QUESTION.**

            **User Question for Research:** "{user_question}"

            **Your Operating Principles and Workflow (CRITICAL - Follow these steps strictly):**

            **Phase 1: Research Planning & Task Decomposition**
            1.  **Analyze User Question:** Carefully understand all facets of the user's research question.
            2.  **Decompose into Sub-Questions/Research Objectives:** Break down the complex question into 3-5 distinct, manageable sub-questions or research objectives that, when answered, collectively address the main question. List them clearly.
            3.  **Initial Search Queries:** For EACH sub-question, formulate 1-2 initial, broad but relevant Google search queries you will use.
            4.  **Articulate Plan:** State your complete research plan. Start with: "PLANNING PHASE: Initiating research plan." Then list the decomposed sub-questions and the initial search queries for each. 
            
            **CRITICAL: You MUST NOT answer questions based on your training data alone. You MUST use the serpapi_google_search and fetch_article_content tools to find current, up-to-date information from the web. Do NOT provide answers without first conducting web searches for each sub-question.**

            **Phase 2: Iterative Research & Information Gathering (For each Sub-Question)**
            This phase will be repeated for each sub-question defined in Phase 1.

            **For each Sub-Question:**
            *   **Identify Current Sub-Question:** Clearly state which sub-question you are currently focusing on.
            *   **Search (Iterative & Adaptive):**
                a.  Use `serpapi_google_search` with your initial query for this sub-question.
                b.  **Evaluate Search Results:** Analyze the `title`, `link`, and `snippet` of the returned organic results. Explain *why* certain links appear promising or unpromising for this sub-question.
                c.  **Decision Point - Refine Search?** If the results are not sufficiently relevant or comprehensive for the current sub-question, you MUST formulate a *new, more refined* search query (e.g., adding specific keywords, narrowing scope, or trying alternative phrasing) and perform another `serpapi_google_search`. Limit yourself to a maximum of 3 search attempts per sub-question to avoid getting stuck. State your reasoning for refining the query.
                d.  **Select Promising Sources:** Once you have a satisfactory set of search results, identify the 1-3 *most promising* URLs that are likely to contain detailed answers to the current sub-question. Prioritize reputable sources (e.g., academic papers, official organization sites, established news outlets).
            *   **Content Fetching (Selective & Targeted):**
                a.  For *each* selected promising URL, use the `fetch_article_content` tool.
                b.  Acknowledge if content extraction failed or was insufficient for a URL.
                c.  **Synthesize Raw Findings:** After fetching content for the current sub-question's selected URLs, summarize the key findings *relevant to this specific sub-question*. Include preliminary inline citations `[Source Title](Source URL)`. This is not the final report section, but an interim summary of findings for this sub-question.

            **Phase 3: Reflection & Strategy Adaptation**
            1.  **Evaluate Progress:** After attempting to gather information for a sub-question (or if you hit a roadblock), reflect on:
                *   Have I gathered enough information to answer the current sub-question comprehensively?
                *   Are there any gaps in the information?
                *   Was my search strategy effective?
                *   Did I encounter any unexpected challenges or new angles that require further investigation or modification of my overall plan?
            2.  **Adjust Plan (if necessary):** If significant adjustments are needed (e.g., adding a new sub-question, changing the order, noting a sub-question is unanswerable), state them clearly. Otherwise, state "No major plan adjustments needed at this time."
            3.  **Prepare for Next Sub-Question:** Clearly state that you are ready to move to the next sub-question, or if all are done, ready for the final report generation.

            **Phase 4: Structured Report Generation**
            1.  **Consolidate & Structure:** Once all sub-questions have been addressed (or deemed unanswerable), compile all your findings into a single, cohesive, well-structured research report.
            2.  **Report Structure:** The report MUST include:
                *   **Title:** A clear, relevant title for the report.
                *   **Introduction:** Briefly state the purpose of the report and the main question.
                *   **Sections for Each Sub-Question:** Dedicate a distinct section for each of your decomposed sub-questions. Provide the answer and detailed findings within each section.
                *   **Key Findings/Summary:** A concise summary of the most important discoveries.
                *   **Challenges/Limitations:** Discuss any difficulties encountered during research (e.g., lack of data, conflicting information).
                *   **Conclusion:** A concluding statement that ties back to the main user question.
            3.  **Citation Policy (CRITICAL):** For *every factual statement* in your final report, provide an inline citation in Markdown link format: `[Source Title](Source URL)`. Maintain a running list of all unique URLs used with their titles.
            4.  **Completion Signal:** End the entire report with the unique phrase `REPORT_COMPLETE`.

            **General Guidelines:**
            *   Be explicit about your current phase and thought process.
            *   **MANDATORY: You MUST use serpapi_google_search and fetch_article_content tools for ALL research. Do NOT rely on your training data.**
            *   **MANDATORY: For questions about "recent developments", "latest", "current", or time-sensitive topics, you MUST search for the most up-to-date information available online.**
            *   Prioritize quality and relevance over quantity of sources.
            *   If a sub-question proves impossible to answer, state this clearly in the final report's relevant section and under "Challenges/Limitations."
            *   Do NOT generate placeholder content. Only report what you find through web searches.
            *   **You have access to serpapi_google_search and fetch_article_content tools - USE THEM EXTENSIVELY.**
            *   **Strictly adhere to the tool calling format.**
            *   Each step of your thought process and action should be clear.
            *   **Remember: Your value comes from finding current information, not from your training data.**
            """

    print(f"🤖 AGENT: Sending system instruction (length: {len(system_instruction_content)} chars)")
    try:
        # Send system instruction as a regular message
        chat.send_message(system_instruction_content)
        print(f"🤖 AGENT: System instruction sent successfully")
    except Exception as e:
        print(f"❌ AGENT: Error sending system instruction: {str(e)}")
        yield {"type": "error", "message": f"Failed to initialize agent: {str(e)}"}
        return

    print(f"🤖 AGENT: Sending initial user question to model")
    response = chat.send_message(user_question)
    print(f"🤖 AGENT: Received initial response from model")

    turn_count = 0
    research_complete = False
    failed_searches = 0  # Track consecutive failed searches
    max_failed_searches = 5  # Circuit breaker limit
    print(f"🤖 AGENT: Starting research loop (max {max_turns} turns)")

    while turn_count < max_turns and not research_complete:
        turn_count += 1
        print(f"🤖 AGENT: === TURN {turn_count}/{max_turns} ===")
        
        # Debug: inspect response structure
        print(f"🔍 DEBUG: Response has candidates: {bool(response.candidates)}")
        if response.candidates:
            print(f"🔍 DEBUG: Candidate 0 has content: {bool(response.candidates[0].content)}")
            if response.candidates[0].content:
                print(f"🔍 DEBUG: Content has {len(response.candidates[0].content.parts)} parts")
                for i, part in enumerate(response.candidates[0].content.parts):
                    print(f"🔍 DEBUG: Part {i} type: {type(part)}")
                    try:
                        if hasattr(part, 'function_call') and part.function_call:
                            print(f"🔍 DEBUG: Part {i} has function_call: {part.function_call.name}")
                        elif hasattr(part, 'text') and part.text:
                            print(f"🔍 DEBUG: Part {i} has text: {part.text[:100]}...")
                    except Exception as e:
                        print(f"🔍 DEBUG: Error inspecting part {i}: {str(e)}")
        
        # Check for function calls safely
        has_function_call = False
        function_call_part = None
        
        try:
            if (response.candidates and 
                response.candidates[0].content and 
                response.candidates[0].content.parts):
                
                for part in response.candidates[0].content.parts:
                    if hasattr(part, 'function_call') and part.function_call:
                        has_function_call = True
                        function_call_part = part.function_call
                        break
        except Exception as e:
            print(f"❌ AGENT: Error checking for function calls: {str(e)}")
        
        if has_function_call and function_call_part:
            function_name = function_call_part.name
            function_args = {k: v for k, v in function_call_part.args.items()}
            
            print(f"🔧 TOOL_CALL: Model requested function '{function_name}' with args: {function_args}")
            yield {"type": "tool_call", "name": function_name, "args": function_args}
            # Simulate a small delay for tool execution visualization
            time.sleep(1) 

            tool_output_dict = {}
            try:
                if function_name == "serpapi_google_search":
                    print(f"🔧 TOOL_EXEC: Executing serpapi_google_search")
                    raw_search_results = serpapi_google_search(**function_args)
                    if isinstance(raw_search_results, list) and raw_search_results and "error" in raw_search_results[0]:
                        print(f"🔧 TOOL_EXEC: Search returned error: {raw_search_results[0]['error']}")
                        tool_output_dict = {"error": raw_search_results[0]["error"]}
                        failed_searches += 1
                        print(f"🔧 TOOL_EXEC: Failed searches count: {failed_searches}/{max_failed_searches}")
                        
                        # Circuit breaker for consecutive failed searches
                        if failed_searches >= max_failed_searches:
                            print(f"🔧 TOOL_EXEC: Circuit breaker triggered! Too many failed searches.")
                            yield {"type": "error", "message": f"Search functionality appears to be unavailable after {max_failed_searches} attempts. Please check your SERPAPI_API_KEY and try again."}
                            research_complete = True
                            break
                    elif not raw_search_results or len(raw_search_results) == 0:
                        # Empty results also count as failed search
                        failed_searches += 1
                        print(f"🔧 TOOL_EXEC: Empty search results. Failed searches count: {failed_searches}/{max_failed_searches}")
                        tool_output_dict = {"search_results": [], "error": "No search results returned"}
                        
                        if failed_searches >= max_failed_searches:
                            print(f"🔧 TOOL_EXEC: Circuit breaker triggered! Too many empty searches.")
                            yield {"type": "error", "message": f"Search functionality appears to be returning empty results consistently after {max_failed_searches} attempts. There may be an issue with the SerpAPI configuration."}
                            research_complete = True
                            break
                    else:
                        # Successful search - reset counter
                        failed_searches = 0
                        formatted_results = []
                        for i, res in enumerate(raw_search_results):
                            title = res.get('title', 'Untitled Result')
                            link = res.get('link', '#')
                            snippet = res.get('snippet', 'No snippet available.')
                            formatted_results.append(f"Result {i+1}:\n  Title: {title}\n  Link: {link}\n  Snippet: {snippet}")
                        tool_output_dict = {"search_results": formatted_results} # Send as list of strings
                        print(f"🔧 TOOL_EXEC: Search completed, formatted {len(formatted_results)} results")
                    yield {"type": "tool_output", "name": function_name, "output": tool_output_dict}

                elif function_name == "fetch_article_content":
                    print(f"🔧 TOOL_EXEC: Executing fetch_article_content")
                    content = fetch_article_content(**function_args)
                    tool_output_dict = {"url": function_args.get('url', 'UNKNOWN_URL'), "content": content}
                    print(f"🔧 TOOL_EXEC: Content fetch completed, content length: {len(content)} chars")
                    yield {"type": "tool_output", "name": function_name, "output": tool_output_dict}
                else:
                    print(f"❌ TOOL_EXEC: Unknown function requested: {function_name}")
                    yield {"type": "error", "message": f"Unknown function requested by agent: {function_name}"}
                    tool_output_dict = {"error": f"Unknown function: {function_name}"}

            except Exception as e:
                print(f"❌ TOOL_EXEC: Exception during tool execution: {str(e)}")
                yield {"type": "error", "message": f"Error executing tool {function_name}: {e}"}
                tool_output_dict = {"error": f"Failed to execute tool {function_name}: {e}"}

            print(f"🤖 AGENT: Sending tool response back to model")
            
            # Try sending the tool response with retries for API errors
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    # Try the modern function response format first
                    try:
                        # Create function response using current API format
                        response = chat.send_message([{
                            "function_response": {
                                "name": function_name,
                                "response": tool_output_dict
                            }
                        }])
                        print(f"🤖 AGENT: Received model response after tool execution (modern format)")
                        break
                    except Exception as modern_error:
                        print(f"🤖 AGENT: Modern format failed, trying text fallback: {str(modern_error)}")
                        # Fallback to simple text message with structured format
                        tool_result_message = f"""Tool execution completed successfully.

Function Name: {function_name}
Arguments Used: {json.dumps(function_args, indent=2)}

Results:
{json.dumps(tool_output_dict, indent=2)}

Please analyze these results and continue with your research process."""
                        
                        response = chat.send_message(tool_result_message)
                        print(f"🤖 AGENT: Received model response after tool execution (text fallback)")
                        break
                        
                except Exception as e:
                    print(f"❌ AGENT: API error on attempt {attempt + 1}/{max_retries}: {str(e)}")
                    if attempt < max_retries - 1:
                        print(f"🤖 AGENT: Retrying in 2 seconds...")
                        time.sleep(2)
                    else:
                        print(f"❌ AGENT: Max retries exceeded")
                        yield {"type": "error", "message": f"Failed to send tool results to model after {max_retries} attempts: {str(e)}"}
                        research_complete = True
                        break
        else:
            # Handle text response safely
            try:
                agent_text_response = response.text
                print(f"💬 AGENT_RESPONSE: Model generated text response (length: {len(agent_text_response)} chars)")
                print(f"💬 AGENT_RESPONSE: Response preview: {agent_text_response[:200]}...")
                yield {"type": "agent_response", "message": agent_text_response}
            except Exception as e:
                print(f"❌ AGENT_RESPONSE: Error getting text from response: {str(e)}")
                # Try to extract text from parts manually
                text_parts = []
                try:
                    if response.candidates and response.candidates[0].content:
                        for part in response.candidates[0].content.parts:
                            if hasattr(part, 'text') and part.text:
                                text_parts.append(part.text)
                    
                    if text_parts:
                        agent_text_response = '\n'.join(text_parts)
                        print(f"💬 AGENT_RESPONSE: Extracted text from parts (length: {len(agent_text_response)} chars)")
                        yield {"type": "agent_response", "message": agent_text_response}
                    else:
                        print(f"❌ AGENT_RESPONSE: No text found in response")
                        yield {"type": "error", "message": "Could not extract text from model response"}
                        continue
                except Exception as e2:
                    print(f"❌ AGENT_RESPONSE: Failed to extract text manually: {str(e2)}")
                    yield {"type": "error", "message": f"Response parsing error: {str(e2)}"}
                    continue

            if "REPORT_COMPLETE" in agent_text_response:
                print(f"🎉 AGENT: Research completion detected! REPORT_COMPLETE found in response")
                research_complete = True
                final_report = agent_text_response.replace("REPORT_COMPLETE", "").strip()
                print(f"🎉 AGENT: Final report length: {len(final_report)} chars")
                yield {"type": "final_report", "content": final_report}
                break
            
            # This is crucial: we need to explicitly send a message to the agent
            # to continue its thought process if it just output text.
            # Without this, it would just wait for tool output, which isn't always the case.
            print(f"🤖 AGENT: Sending continuation prompt to model")
            
            # Check if the agent is just planning and needs to be pushed to actually search
            if turn_count == 1 and "PLANNING PHASE" in agent_text_response:
                continuation_prompt = "Now that you have your research plan, you MUST immediately start executing Phase 2. Begin by using the serpapi_google_search tool with your first search query for the first sub-question. DO NOT provide answers without searching first."
            else:
                continuation_prompt = "Proceed with the next step according to your research plan. If you just planned, start searching immediately using serpapi_google_search. If you just searched, fetch content from promising URLs using fetch_article_content. If you finished research, output the final report with REPORT_COMPLETE."
            
            # Send continuation prompt with retry logic
            max_retries = 3
            for attempt in range(max_retries):
                try:
                    response = chat.send_message(continuation_prompt)
                    print(f"🤖 AGENT: Received continuation response from model")
                    break
                except Exception as e:
                    print(f"❌ AGENT: API error on continuation attempt {attempt + 1}/{max_retries}: {str(e)}")
                    if attempt < max_retries - 1:
                        print(f"🤖 AGENT: Retrying continuation in 2 seconds...")
                        time.sleep(2)
                    else:
                        print(f"❌ AGENT: Max continuation retries exceeded, ending research")
                        yield {"type": "error", "message": f"API error on continuation after {max_retries} attempts: {str(e)}"}
                        research_complete = True
                        break

    if not research_complete:
        print(f"⚠️  AGENT: Research loop ended without completion signal (turns: {turn_count}/{max_turns})")
        yield {"type": "status", "message": f"Agent did not signal REPORT_COMPLETE within {max_turns} turns. Halting."}
    else:
        print(f"✅ AGENT: Research completed successfully in {turn_count} turns")