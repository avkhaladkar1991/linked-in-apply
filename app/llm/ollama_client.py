import ollama

MODEL = "qwen2.5:3b"

def generate_response(prompt):
    response = ollama.chat(
        model=MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    return response["message"]["content"]


if __name__ == "__main__":
    prompt = "Write a professional email asking HR about Senior DevOps Engineer openings."

    result = generate_response(prompt)

    print("\nAI RESPONSE:\n")
    print(result)