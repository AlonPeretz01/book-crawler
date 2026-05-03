import pandas as pd
import numpy as np

# books_data = pd.read_csv("output/books_raw.csv")


def sort_dataframe(data: pd.DataFrame):
    head_books = data.head(10)
    print(head_books)
    head_books.to_csv('output/books_before_sort.csv', index=False)
    data_sorted = data.sort_values(by='Title')
    head_sorted = data_sorted.head(10)
    print(head_sorted)
    head_sorted.to_csv('output/books_after_sort.csv', index=False)


def add_is_expensive_and_authors(data: pd.DataFrame, col_1: str, col_2: str):
    median_price = np.median(data[col_1])
    data['IsExpensive'] = np.where(data[col_1] > median_price, 1, 0)
    data['NumberOfAuthors'] = data[col_2].str.split(',').str.len()
    data.to_csv('output/books_processed.csv', index=False)
    data.to_json(
        "output/books_processed.json",
        orient="records",
        indent=4,
        force_ascii=False
    )
    print(data.head(10))
    data.head(10).to_csv("output/books_processed_preview.csv", index=False)


if __name__ == "__main__":
    books_data = pd.read_csv("output/books_raw.csv")
    sort_dataframe(books_data)
    add_is_expensive_and_authors(books_data, "Price in NIS", "Authors")