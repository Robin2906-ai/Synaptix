import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai_analyzer import analyze_article


def main():
    title = "NVIDIA announces a new AI chip for data centers"
    description = """
NVIDIA has announced a new artificial intelligence processor
designed to improve the performance of AI workloads in data centers.

The company says the chip will provide better performance
and energy efficiency for modern AI applications.
"""

    print("\nSending article to AI...")
    result = analyze_article(title, description)

    print("\n============================================")
    print("           AI ARTICLE ANALYSIS")
    print("============================================")
    print("\nTech:", result["is_tech"])
    print("Category:", result["category"])
    print("Companies:", result["companies"])
    print("Technologies:", result["technologies"])
    print("Importance:", result["importance"])
    print("Summary:", result["summary"])
    print("Beginner Explanation:", result["beginner_explanation"])
    print("Why It Matters:", result["why_it_matters"])
    print("\n============================================")
    print("              TEST COMPLETE")
    print("============================================")


if __name__ == "__main__":
    main()
