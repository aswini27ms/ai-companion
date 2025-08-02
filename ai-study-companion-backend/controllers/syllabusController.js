const fs = require('fs');
const path = require('path');
const axios = require('axios');
const FormData = require('form-data');
const PDFDocument = require('pdfkit');
const fsExtra = require('fs-extra');
require('dotenv').config();

const uploadSyllabus = async (req, res) => {
  try {
    const file = req.file;
    if (!file) return res.status(400).json({ message: 'No file uploaded' });

    const form = new FormData();
    const filePath = path.join(__dirname, '../uploads/', file.filename);
    form.append('pdf', fs.createReadStream(filePath));

    // Send to Python microservice
    const response = await axios.post('http://localhost:8000/extract-topics', form, {
      headers: form.getHeaders(),
    });

    const topics = response.data.topics;

    try {
      const questionsResponse = await axios.post('http://localhost:8000/generate-questions', {
        topics: topics
      });

      const pdfFilename = `questions_${Date.now()}.pdf`;
      const pdfPath = path.join(__dirname, '../question_pdfs', pdfFilename);
      await fsExtra.ensureDir(path.dirname(pdfPath));

      const doc = new PDFDocument({
        margin: 50,
        size: 'A4',
        info: {
          Title: 'Generated Questions from Syllabus',
          Author: 'Orivox AI',
          Subject: 'Study Questions',
          Keywords: 'syllabus,questions,study',
          CreationDate: new Date()
        }
      });

      const stream = fs.createWriteStream(pdfPath);
      doc.pipe(stream);

      // Title Page
      doc.font('Helvetica-Bold')
        .fontSize(22)
        .text('🧾 Generated Questions from Syllabus', {
          align: 'center',
          underline: true
        });

      doc.moveDown(2);
      doc.font('Helvetica')
        .fontSize(14)
        .text('Auto-generated with ❤️ by Orivox', {
          align: 'center'
        });

      doc.addPage();

      // Questions rendering
      questionsResponse.data.forEach((item, index) => {
        doc.font('Helvetica-Bold')
          .fontSize(16)
          .fillColor('#2c3e50')
          .text(`Topic ${index + 1}: ${item.topic}`, {
            underline: true
          });

        doc.moveDown(0.5);

        const questions = Array.isArray(item.questions)
          ? item.questions
          : item.questions.split('\n').filter(q => q.trim() !== '');

        let questionCounter = 1;

        questions.forEach((q) => {
          doc.font('Helvetica-Bold')
            .fontSize(12)
            .fillColor('black')
            .text(`Q${questionCounter++}: ${q.trim()}`, {
              indent: 15,
              lineGap: 6
            });

          doc.moveDown(0.3); // spacing between questions
        });

        if (index < questionsResponse.data.length - 1) {
          doc.addPage();
        }
      });

      doc.end();
      await new Promise(resolve => stream.on('finish', resolve));

      res.status(200).json({
        message: 'Syllabus processed successfully',
        filename: file.filename,
        pdfFilename: pdfFilename,
        topics,
        questions: questionsResponse.data,
        pdfUrl: `/api/questions/pdf/${pdfFilename}`
      });

    } catch (error) {
      console.error('Error generating questions:', error.message);
      res.status(200).json({
        message: 'Topics extracted but failed to generate questions',
        filename: file.filename,
        topics,
        error: error.message
      });
    }

  } catch (err) {
    console.error('Error:', err.message);
    res.status(500).json({
      message: 'Server error',
      error: err.message,
      stack: process.env.NODE_ENV === 'development' ? err.stack : undefined
    });
  }
};

module.exports = { uploadSyllabus };
