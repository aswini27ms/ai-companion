const express = require('express');
const mongoose = require('mongoose');
const dotenv = require('dotenv');
const cors = require('cors');
const path = require('path');
const fs = require('fs-extra');

dotenv.config();
const app = express();
app.use(express.json());
app.use(cors());

// Ensure question_pdfs directory exists
const questionPdfsDir = path.join(__dirname, 'question_pdfs');
fs.ensureDirSync(questionPdfsDir);

// Routes
const syllabusRoutes = require('./routes/syllabusRoutes');
app.use('/api/syllabus', syllabusRoutes);

// Serve generated PDFs
app.get('/api/questions/pdf/:filename', (req, res) => {
  const { filename } = req.params;
  // Normalize the path to handle Windows backslashes
  const safeFilename = path.normalize(filename).replace(/^(\/|\\)+/, '');
  const filePath = path.join(questionPdfsDir, safeFilename);
  
  console.log('Looking for PDF at:', filePath); // Debug log
  
  if (fs.existsSync(filePath)) {
    console.log('PDF found, sending to client...'); // Debug log
    res.download(filePath, `questions_${Date.now()}.pdf`, (err) => {
      if (err) {
        console.error('Error downloading file:', err);
        if (!res.headersSent) {
          res.status(500).json({ error: 'Error downloading file', details: err.message });
        }
      }
    });
  } else {
    console.error('PDF not found at:', filePath); // Debug log
    res.status(404).json({ 
      error: 'File not found',
      requested: filename,
      resolvedPath: filePath,
      directoryExists: fs.existsSync(questionPdfsDir),
      filesInDir: fs.readdirSync(questionPdfsDir)
    });
  }
});

mongoose.connect(process.env.MONGO_URI, {
  useNewUrlParser: true,
  useUnifiedTopology: true
}).then(() => console.log("MongoDB connected"))
  .catch(err => console.error(err));

const PORT = process.env.PORT || 5000;
app.listen(PORT, () => {
  console.log(`Server running on port ${PORT}`);
});
