
import ollama

MODEL_NAME = "qwen2.5:3b"


def ask_qwen(system_prompt, user_prompt):

    try:
        response = ollama.chat(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": user_prompt
                }
            ],
            options={
                "temperature": 0.2
            }
        )

        return response["message"]["content"]

    except Exception as error:
        print("Qwen Error:", error)
        raise

