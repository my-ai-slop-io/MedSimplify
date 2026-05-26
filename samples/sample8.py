import os
import sys
from google.colab import userdata
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

# --- Configuration ---
os.environ['GOOGLE_API_KEY'] = userdata.get('GEMINI')

try:
    llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0.7)
    print(f"Language model initialized: {llm.model}")
except Exception as e:
    print(f"Error initializing language model: {e}", file=sys.stderr)
    sys.exit(1)

# 1. Initial Generation
generation_chain = (
    ChatPromptTemplate.from_messages([
        ("system", "Write a short, simple product description for a new smart coffee mug."),
        ("user", "{product_details}")
    ])
    | llm
    | StrOutputParser()
)

# 2. Critique
critique_chain = (
    ChatPromptTemplate.from_messages([
        ("system", """Critique the following product description based on clarity, conciseness, and appeal.
        Provide specific suggestions for improvement."""),
        ("user", "Product Description to Critique:\n{initial_description}")
    ])
    | llm
    | StrOutputParser()
)

# 3. Refinement ✅ FIXED HERE
refinement_chain = (
    ChatPromptTemplate.from_messages([
        ("human", """Based on these product details: {product_details}

        And this critique: {critique}

        Please write an improved product description.""")
    ])
    | llm
    | StrOutputParser()
)

# --- Build the Full Reflection Chain ---
full_reflection_chain = (
    RunnablePassthrough.assign(
        initial_description=generation_chain
    )
    | RunnablePassthrough.assign(
        critique=critique_chain
    )
    | refinement_chain
)

# --- Run the Chain ---
async def run_reflection_example(product_details: str):
    print(f"\n--- Running Reflection Example for Product: '{product_details}' ---")
    try:
        final_refined_description = await full_reflection_chain.ainvoke(
            {"product_details": product_details}
        )
        print("\n--- Final Refined Product Description ---")
        print(final_refined_description)
    except Exception as e:
        print(f"\nAn error occurred during chain execution: {e}")

# --- Run in Colab ---
await run_reflection_example("A mug that keeps coffee hot and can be controlled by a smartphone app.")