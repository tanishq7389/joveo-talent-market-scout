from src.agent.llm import get_llm, get_model_info


def main():
    print("Configured model strategy:")

    model_info = get_model_info()

    print("Primary:", model_info["primary_model"])
    print("Fallback:", model_info["fallback_model"])

    print("\nTesting Gemini model chain...")

    model = get_llm()

    try:
        response = model.invoke(
            "Reply with exactly: GEMINI CONNECTION SUCCESSFUL"
        )

        print("\nResponse:", response.content)
        print("\nPASS: Model chain responded successfully.")

    except Exception as error:
        print("\nFAIL: Both models failed.")
        print("Error:", str(error))


if __name__ == "__main__":
    main()