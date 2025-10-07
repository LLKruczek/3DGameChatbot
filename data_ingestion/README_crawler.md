# IUSB CS Website Crawler

This Python script crawls the Indiana University South Bend Computer Science website (https://www.cs.iusb.edu/) and saves the webpages locally.

## Features

- **Respectful Crawling**: Respects robots.txt and includes delays between requests
- **Comprehensive Logging**: Detailed logs of the crawling process
- **Metadata Storage**: Saves both HTML content and metadata for each page
- **Link Discovery**: Automatically discovers and follows links within the same domain
- **Error Handling**: Robust error handling for network issues and invalid URLs
- **Rate Limiting**: Configurable delays between requests to be respectful to the server

## Installation

1. Install the required dependencies:
```bash
pip install -r requirements.txt
```

## Usage

### Basic Usage

Run the crawler with default settings:
```bash
python iusb_crawler.py
```

### Custom Configuration

You can modify the crawler settings in the `main()` function:

```python
crawler = IUSBCrawler(
    base_url="https://www.cs.iusb.edu/",
    output_dir="crawled_pages",
    max_pages=50,  # Maximum number of pages to crawl
    delay=2.0      # Delay between requests in seconds
)
```

## Output

The crawler creates the following structure:

```
crawled_pages/
├── index.html                    # Main page
├── index.json                    # Metadata for main page
├── about.html                    # About page
├── about.json                    # Metadata for about page
├── people.html                   # People page
├── people.json                   # Metadata for people page
├── crawl_summary.json            # Summary of the entire crawl
└── ... (other pages)
```

### File Formats

- **HTML files**: Raw HTML content of each webpage
- **JSON files**: Metadata including:
  - Original URL
  - Page title
  - List of links found on the page
  - Crawl timestamp
  - File path

### Logs

The crawler creates a `crawler.log` file with detailed information about:
- Crawling progress
- Errors encountered
- Pages successfully saved
- Robots.txt compliance

## Configuration Options

- `base_url`: Starting URL for the crawl
- `output_dir`: Directory to save crawled pages
- `max_pages`: Maximum number of pages to crawl (default: 50)
- `delay`: Delay between requests in seconds (default: 2.0)

## Ethical Considerations

This crawler is designed to be respectful:
- Respects robots.txt
- Includes delays between requests
- Uses proper User-Agent headers
- Limits the number of pages crawled
- Only crawls pages from the same domain

## Requirements

- Python 3.7+
- beautifulsoup4
- lxml
- requests

## License

This script is for educational purposes. Please ensure you have permission to crawl any website and respect the website's terms of service. 