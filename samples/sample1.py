import os

from openai import OpenAI

client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])

response = client.responses.create(
  model="gpt-5-nano",
  input="You are an intelligent travel assistant agent that helps employees plan and book business trips. Give an example of how you would assist a user asking for flight options from amsterdam to calabria in 20th of december.",
  store=True,
)

print(response.output_text)