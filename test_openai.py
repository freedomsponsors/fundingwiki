"""Manually check OpenAI embeddings with the API key from the environment.

This script is intentionally safe to import during pytest collection.
"""
import os


def main():
    from openai import OpenAI

    client = OpenAI(api_key=os.environ.get('OPENAI_API_KEY'))
    result = client.embeddings.create(
        model='text-embedding-3-small',
        input='test',
    )
    print(result.data[0].embedding[:5])


if __name__ == '__main__':
    main()
