# Nepal Legal Assistant 🇳🇵

A beautiful, AI-powered legal assistant for Nepal's Constitution and legal framework. Built with FastAPI backend and a stunning Nepal-themed frontend.

## Features

- 🤖 **AI-Powered Legal Assistance**: Get answers about Nepal's Constitution and laws
- 🎨 **Beautiful Nepal Theme**: Inspired by Nepal's mountains, flag colors, and cultural elements
- 🌐 **Bilingual Support**: English and Nepali language support
- 📱 **Responsive Design**: Works perfectly on desktop, tablet, and mobile
- ⚡ **Fast & Modern**: Built with FastAPI and modern web technologies
- 🔍 **Smart Document Search**: Vector-based search through legal documents
- 📖 **Source References**: See exactly which legal documents support each answer

## Tech Stack

### Backend
- **FastAPI**: High-performance web framework
- **LangChain**: AI/LLM integration framework
- **Ollama**: Local LLM inference
- **ChromaDB**: Vector database for document search
- **PyPDF2**: PDF document processing

### Frontend
- **HTML5/CSS3**: Modern web standards
- **JavaScript (ES6+)**: Interactive functionality
- **Font Awesome**: Beautiful icons
- **Google Fonts**: Noto Sans Devanagari & Inter fonts

## Quick Start

### Prerequisites
- Python 3.8+
- Ollama installed with Mistral 7B model
- Git

### Installation

1. **Clone and setup the project:**
   ```bash
   cd nepali_legal_app
   ```

2. **Install backend dependencies:**
   ```bash
   cd backend
   pip install -r requirements.txt
   ```

3. **Setup Ollama (if not already done):**
   ```bash
   # Install Ollama from https://ollama.ai
   ollama pull mistral:7b
   ollama pull mxbai-embed-large
   ```

4. **Prepare your legal documents:**
   - Place your PDF legal documents in the project root
   - Update the `pdf_file` variable in `vector.py` if needed

5. **Run the application:**
   ```bash
   # From the backend directory
   python main.py
   ```

6. **Open your browser and visit:**
   ```
   http://localhost:8000
   ```

## Project Structure

```
nepali_legal_app/
├── backend/
│   ├── main.py              # FastAPI application
│   └── requirements.txt     # Python dependencies
├── frontend/
│   ├── templates/
│   │   └── index.html      # Main HTML template
│   └── static/
│       ├── css/
│       │   └── style.css   # Nepal-themed styles
│       └── js/
│           ├── script.js   # Application logic
│           └── sw.js       # Service worker
└── README.md
```

## Configuration

### Environment Variables
Create a `.env` file in the backend directory:

```env
# Ollama Configuration
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=mistral:7b
EMBEDDING_MODEL=mxbai-embed-large

# Application Configuration
APP_HOST=0.0.0.0
APP_PORT=8000
DEBUG=True

# Document Configuration
PDF_CHUNK_SIZE=1000
PDF_CHUNK_OVERLAP=200
VECTOR_DB_PATH=./new_db
```

### Ollama Models
The application uses these Ollama models:
- **mistral:7b**: Main language model for answering questions
- **mxbai-embed-large**: Embedding model for document vectorization

## API Endpoints

- `GET /`: Main application interface
- `POST /api/ask`: Submit legal questions
- `GET /api/health`: Check API health status
- `GET /api/info`: Get API information

## Nepal Theme Elements

The design incorporates authentic Nepal-inspired elements:

- **Colors**: Nepal flag colors (crimson red, blue, white)
- **Typography**: Noto Sans Devanagari for Nepali text
- **Visual Elements**: Mountain silhouettes, stars, gradient overlays
- **Cultural Integration**: Bilingual content, legal scales symbolism

## Sample Questions

Try asking these sample questions:

- "What are the fundamental rights in Nepal Constitution?"
- "What is the penalty for marijuana possession in Nepal?"
- "What are the citizenship provisions in Nepal?"
- "How does the court system work in Nepal?"
- "What are the directive principles in Nepal Constitution?"

## Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## Legal Disclaimer

⚠️ **Important**: This application provides legal information for educational purposes only. It is not a substitute for professional legal advice. For specific legal matters, always consult with a qualified lawyer licensed to practice in Nepal.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- Nepal Constitution and legal framework
- Ollama team for local LLM inference
- LangChain for AI integration
- FastAPI for the excellent web framework
- All contributors to open-source legal document digitization

---

**Made with ❤️ for Nepal** 🇳🇵

*Building technology to make legal information accessible to all Nepali citizens.*
