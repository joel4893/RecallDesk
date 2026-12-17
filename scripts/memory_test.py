
import sys

from app.memory import (
    close,
    create_memory_bank,
    recall_interactions,
    reflect_on_customer,
    retain_interaction,
)


def main():
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.memory_test seed|recall")
        raise SystemExit(1)

    mode = sys.argv[1]

    try:
        if mode == "seed":
            bank = create_memory_bank()
            print(f"Memory bank created: {bank.bank_id}")

            retain_interaction(
                """
                Synthetic customer Priya Sharma contacted support
                about a duplicate payment of INR 2000 for order
                ORD-1042.

                The support agent investigated the transaction.
                The payment provider response was lost, so the
                refund outcome remained unknown.

                Priya prefers receiving updates through email.
                No refund was confirmed during this interaction.
                """
            )

            print("Interaction retained successfully.")

        elif mode == "recall":
            result = recall_interactions(
                "What happened in Priya's previous support case? "
                "What was the payment amount, order ID, and "
                "verified refund outcome? What communication "
                "preference did she express?"
            )

            print("\n--- RECALLED MEMORIES ---")

            if not result.results:
                print("No memories found.")
            else:
                for memory in result.results:
                    print(memory.text)

            reflection = reflect_on_customer(
                "Summarize Priya's previous support issue, "
                "what remains unresolved, and what the next "
                "support agent should know."
            )

            print("\n--- REFLECTED CONTEXT ---")
            print(reflection.text)

        else:
            raise ValueError("Mode must be seed or recall")

    finally:
        close()


if __name__ == "__main__":
    main()
