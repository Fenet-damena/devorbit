"""Try it: python -m app.code_search FOLDER "your question" """

import argparse

from .index import CodeIndex


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.code_search", description="Search code")
    parser.add_argument("folder")
    parser.add_argument("question")
    parser.add_argument("--limit", type=int, default=5)
    options = parser.parse_args()

    index = CodeIndex.from_folder(options.folder)
    print(f"Read {len(index.chunks)} pieces of code. Skipped {len(index.skipped)} files.\n")
    results = index.search(options.question, options.limit)
    if not results:
        print("Nothing matched. Try other words, or a function name.")
    for number, result in enumerate(results, 1):
        chunk = result.chunk
        print(f"{number}. {chunk.path}:{chunk.start_line}-{chunk.end_line}  {chunk.name or 'file'}")
        print(f"   score {result.score:.1f}, matched: {', '.join(result.matched)}")


if __name__ == "__main__":
    main()
