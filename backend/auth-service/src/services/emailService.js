const nodemailer = require('nodemailer');
const logger = require('../utils/logger');

class EmailService {
  constructor() {
    this.transporter = null;
    this.initializeTransporter();
  }

  // Initialize email transporter
  initializeTransporter() {
    try {
      // Configure based on environment
      if (process.env.NODE_ENV === 'production') {
        // Production email configuration (e.g., SendGrid, AWS SES)
        this.transporter = nodemailer.createTransporter({
          service: process.env.EMAIL_SERVICE || 'SendGrid',
          auth: {
            user: process.env.EMAIL_USER,
            pass: process.env.EMAIL_PASSWORD
          }
        });
      } else {
        // Development configuration (e.g., Ethereal Email for testing)
        this.transporter = nodemailer.createTransporter({
          host: process.env.SMTP_HOST || 'smtp.ethereal.email',
          port: process.env.SMTP_PORT || 587,
          secure: false,
          auth: {
            user: process.env.SMTP_USER,
            pass: process.env.SMTP_PASSWORD
          }
        });
      }

      logger.info('✅ Email service initialized successfully');
    } catch (error) {
      logger.error('Failed to initialize email service:', error);
    }
  }

  // Send verification email
  async sendVerificationEmail(email, name, verificationToken) {
    try {
      const verificationUrl = `${process.env.FRONTEND_URL}/verify-email/${verificationToken}`;
      
      const mailOptions = {
        from: {
          name: 'EcoLearn AI',
          address: process.env.FROM_EMAIL || 'noreply@ecolearn.ai'
        },
        to: email,
        subject: '🌱 Welcome to EcoLearn AI - Verify Your Email',
        html: this.getVerificationEmailTemplate(name, verificationUrl),
        text: `
          Hi ${name},
          
          Welcome to EcoLearn AI! Please verify your email address by clicking the link below:
          ${verificationUrl}
          
          This link will expire in 24 hours.
          
          If you didn't create an account, please ignore this email.
          
          Best regards,
          The EcoLearn AI Team
        `
      };

      const result = await this.transporter.sendMail(mailOptions);
      logger.info(`Verification email sent to: ${email}`);
      return result;
    } catch (error) {
      logger.error('Error sending verification email:', error);
      throw error;
    }
  }

  // Send password reset email
  async sendPasswordResetEmail(email, name, resetToken) {
    try {
      const resetUrl = `${process.env.FRONTEND_URL}/reset-password/${resetToken}`;
      
      const mailOptions = {
        from: {
          name: 'EcoLearn AI',
          address: process.env.FROM_EMAIL || 'noreply@ecolearn.ai'
        },
        to: email,
        subject: '🔒 EcoLearn AI - Password Reset Request',
        html: this.getPasswordResetEmailTemplate(name, resetUrl),
        text: `
          Hi ${name},
          
          You requested a password reset for your EcoLearn AI account.
          
          Click the link below to reset your password:
          ${resetUrl}
          
          This link will expire in 1 hour.
          
          If you didn't request this reset, please ignore this email.
          
          Best regards,
          The EcoLearn AI Team
        `
      };

      const result = await this.transporter.sendMail(mailOptions);
      logger.info(`Password reset email sent to: ${email}`);
      return result;
    } catch (error) {
      logger.error('Error sending password reset email:', error);
      throw error;
    }
  }

  // Send welcome email after successful verification
  async sendWelcomeEmail(email, name, userRole) {
    try {
      const dashboardUrl = `${process.env.FRONTEND_URL}/dashboard`;
      
      const mailOptions = {
        from: {
          name: 'EcoLearn AI',
          address: process.env.FROM_EMAIL || 'noreply@ecolearn.ai'
        },
        to: email,
        subject: '🎉 Welcome to EcoLearn AI - Your Environmental Learning Journey Begins!',
        html: this.getWelcomeEmailTemplate(name, userRole, dashboardUrl),
        text: `
          Hi ${name},
          
          Welcome to EcoLearn AI! Your email has been verified and your account is now active.
          
          As a ${userRole}, you can now:
          - Access personalized environmental learning content
          - Earn EcoCoins and achievements for real-world environmental actions
          - Track your environmental impact
          - Connect with other environmental enthusiasts
          
          Get started: ${dashboardUrl}
          
          Best regards,
          The EcoLearn AI Team
        `
      };

      const result = await this.transporter.sendMail(mailOptions);
      logger.info(`Welcome email sent to: ${email}`);
      return result;
    } catch (error) {
      logger.error('Error sending welcome email:', error);
      throw error;
    }
  }

  // Send achievement notification email
  async sendAchievementNotification(email, name, achievement) {
    try {
      const mailOptions = {
        from: {
          name: 'EcoLearn AI',
          address: process.env.FROM_EMAIL || 'noreply@ecolearn.ai'
        },
        to: email,
        subject: `🏆 Congratulations! New Achievement Unlocked: ${achievement.title}`,
        html: this.getAchievementEmailTemplate(name, achievement),
        text: `
          Hi ${name},
          
          Congratulations! You've unlocked a new achievement: ${achievement.title}
          
          Description: ${achievement.description}
          Environmental Impact: ${JSON.stringify(achievement.environmentalImpact)}
          Reward Points: ${achievement.rewardPoints}
          EcoCoins Earned: ${achievement.ecoCoins}
          
          Keep up the great work in making our planet greener!
          
          Best regards,
          The EcoLearn AI Team
        `
      };

      const result = await this.transporter.sendMail(mailOptions);
      logger.info(`Achievement notification sent to: ${email}`);
      return result;
    } catch (error) {
      logger.error('Error sending achievement notification:', error);
      throw error;
    }
  }

  // Send weekly progress report
  async sendWeeklyReport(email, name, progressData) {
    try {
      const mailOptions = {
        from: {
          name: 'EcoLearn AI',
          address: process.env.FROM_EMAIL || 'noreply@ecolearn.ai'
        },
        to: email,
        subject: '📊 Your Weekly Environmental Impact Report',
        html: this.getWeeklyReportTemplate(name, progressData),
        text: `
          Hi ${name},
          
          Here's your weekly environmental impact report:
          
          Achievements This Week: ${progressData.weeklyAchievements}
          Total EcoCoins: ${progressData.totalEcoCoins}
          Carbon Offset: ${progressData.carbonOffset} kg CO2
          Trees Planted: ${progressData.treesPlanted}
          Waste Recycled: ${progressData.wasteRecycled} kg
          
          Keep making a difference!
          
          Best regards,
          The EcoLearn AI Team
        `
      };

      const result = await this.transporter.sendMail(mailOptions);
      logger.info(`Weekly report sent to: ${email}`);
      return result;
    } catch (error) {
      logger.error('Error sending weekly report:', error);
      throw error;
    }
  }

  // Email templates
  getVerificationEmailTemplate(name, verificationUrl) {
    return `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Verify Your Email - EcoLearn AI</title>
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background: linear-gradient(135deg, #4CAF50, #2E7D32); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }
          .content { background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }
          .button { display: inline-block; background: #4CAF50; color: white; padding: 15px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }
          .footer { text-align: center; margin-top: 30px; color: #666; font-size: 14px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>🌱 Welcome to EcoLearn AI!</h1>
            <p>Your journey to environmental excellence starts here</p>
          </div>
          <div class="content">
            <h2>Hi ${name},</h2>
            <p>Thank you for joining EcoLearn AI, the next-generation platform for environmental education and impact!</p>
            <p>To get started with your personalized learning experience, please verify your email address:</p>
            <div style="text-align: center;">
              <a href="${verificationUrl}" class="button">Verify Email Address</a>
            </div>
            <p>Once verified, you'll be able to:</p>
            <ul>
              <li>🎯 Access AI-powered personalized learning paths</li>
              <li>🏆 Earn EcoCoins and NFT achievements</li>
              <li>🌍 Track your real-world environmental impact</li>
              <li>👥 Connect with environmental enthusiasts</li>
              <li>📊 Monitor your progress with advanced analytics</li>
            </ul>
            <p><strong>This verification link expires in 24 hours.</strong></p>
            <p>If you didn't create this account, please ignore this email.</p>
          </div>
          <div class="footer">
            <p>Best regards,<br>The EcoLearn AI Team</p>
            <p><small>This is an automated message. Please do not reply to this email.</small></p>
          </div>
        </div>
      </body>
      </html>
    `;
  }

  getPasswordResetEmailTemplate(name, resetUrl) {
    return `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Password Reset - EcoLearn AI</title>
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background: linear-gradient(135deg, #FF9800, #F57C00); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }
          .content { background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }
          .button { display: inline-block; background: #FF9800; color: white; padding: 15px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }
          .footer { text-align: center; margin-top: 30px; color: #666; font-size: 14px; }
          .warning { background: #fff3cd; border: 1px solid #ffeaa7; padding: 15px; border-radius: 5px; margin: 20px 0; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>🔒 Password Reset Request</h1>
            <p>EcoLearn AI Account Security</p>
          </div>
          <div class="content">
            <h2>Hi ${name},</h2>
            <p>We received a request to reset the password for your EcoLearn AI account.</p>
            <div style="text-align: center;">
              <a href="${resetUrl}" class="button">Reset Password</a>
            </div>
            <div class="warning">
              <strong>⚠️ Security Notice:</strong>
              <ul>
                <li>This link expires in 1 hour for security</li>
                <li>If you didn't request this reset, please ignore this email</li>
                <li>Your password remains unchanged until you complete the reset</li>
              </ul>
            </div>
            <p>For your account security, we recommend:</p>
            <ul>
              <li>Using a strong, unique password</li>
              <li>Enabling two-factor authentication</li>
              <li>Not sharing your login credentials</li>
            </ul>
          </div>
          <div class="footer">
            <p>Best regards,<br>The EcoLearn AI Security Team</p>
            <p><small>This is an automated security message. Please do not reply to this email.</small></p>
          </div>
        </div>
      </body>
      </html>
    `;
  }

  getWelcomeEmailTemplate(name, userRole, dashboardUrl) {
    return `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Welcome to EcoLearn AI</title>
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background: linear-gradient(135deg, #4CAF50, #8BC34A); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }
          .content { background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }
          .button { display: inline-block; background: #4CAF50; color: white; padding: 15px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }
          .feature-box { background: white; padding: 20px; margin: 15px 0; border-radius: 8px; border-left: 4px solid #4CAF50; }
          .footer { text-align: center; margin-top: 30px; color: #666; font-size: 14px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>🎉 Welcome to EcoLearn AI!</h1>
            <p>Your environmental learning journey begins now</p>
          </div>
          <div class="content">
            <h2>Hi ${name},</h2>
            <p>Congratulations! Your email has been verified and your EcoLearn AI account is now active.</p>
            
            <div class="feature-box">
              <h3>🎯 As a ${userRole}, you can now:</h3>
              <ul>
                <li>Access AI-powered personalized learning content</li>
                <li>Earn EcoCoins for verified environmental actions</li>
                <li>Unlock NFT achievements with real impact data</li>
                <li>Track your carbon footprint reduction</li>
                <li>Join environmental challenges and competitions</li>
                <li>Connect with like-minded environmental enthusiasts</li>
              </ul>
            </div>

            <div style="text-align: center;">
              <a href="${dashboardUrl}" class="button">Start Your Journey</a>
            </div>

            <div class="feature-box">
              <h3>🌱 Quick Start Tips:</h3>
              <ol>
                <li>Complete your profile to get personalized content</li>
                <li>Take the learning style assessment</li>
                <li>Start with beginner-friendly environmental challenges</li>
                <li>Connect your IoT sensors (if available)</li>
                <li>Join your institution's environmental community</li>
              </ol>
            </div>

            <p>Need help getting started? Check out our <a href="${process.env.FRONTEND_URL}/help">Help Center</a> or contact our support team.</p>
          </div>
          <div class="footer">
            <p>Best regards,<br>The EcoLearn AI Team</p>
            <p><small>Together, we're building a more sustainable future! 🌍</small></p>
          </div>
        </div>
      </body>
      </html>
    `;
  }

  getAchievementEmailTemplate(name, achievement) {
    return `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Achievement Unlocked - EcoLearn AI</title>
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background: linear-gradient(135deg, #FFD700, #FFA000); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }
          .content { background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }
          .achievement-card { background: white; padding: 25px; margin: 20px 0; border-radius: 10px; border: 2px solid #FFD700; text-align: center; }
          .impact-stats { display: flex; justify-content: space-around; margin: 20px 0; }
          .stat { text-align: center; }
          .footer { text-align: center; margin-top: 30px; color: #666; font-size: 14px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>🏆 Achievement Unlocked!</h1>
            <p>Congratulations on your environmental impact!</p>
          </div>
          <div class="content">
            <h2>Hi ${name},</h2>
            <p>Amazing work! You've unlocked a new achievement that makes a real difference for our planet.</p>
            
            <div class="achievement-card">
              <h3>🌟 ${achievement.title}</h3>
              <p>${achievement.description}</p>
              <div class="impact-stats">
                <div class="stat">
                  <strong>${achievement.rewardPoints}</strong><br>
                  <small>Reward Points</small>
                </div>
                <div class="stat">
                  <strong>${achievement.ecoCoins}</strong><br>
                  <small>EcoCoins</small>
                </div>
              </div>
            </div>

            <h3>🌍 Your Environmental Impact:</h3>
            <ul>
              ${Object.entries(achievement.environmentalImpact).map(([key, value]) => 
                `<li><strong>${key}:</strong> ${value}</li>`
              ).join('')}
            </ul>

            <p>Keep up the fantastic work! Every action you take brings us closer to a sustainable future.</p>
          </div>
          <div class="footer">
            <p>Best regards,<br>The EcoLearn AI Team</p>
            <p><small>Your actions today shape tomorrow's world! 🌱</small></p>
          </div>
        </div>
      </body>
      </html>
    `;
  }

  getWeeklyReportTemplate(name, progressData) {
    return `
      <!DOCTYPE html>
      <html>
      <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Weekly Progress Report - EcoLearn AI</title>
        <style>
          body { font-family: Arial, sans-serif; line-height: 1.6; color: #333; }
          .container { max-width: 600px; margin: 0 auto; padding: 20px; }
          .header { background: linear-gradient(135deg, #2196F3, #1976D2); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }
          .content { background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }
          .stats-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; margin: 20px 0; }
          .stat-card { background: white; padding: 20px; border-radius: 8px; text-align: center; border-left: 4px solid #2196F3; }
          .footer { text-align: center; margin-top: 30px; color: #666; font-size: 14px; }
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>📊 Weekly Progress Report</h1>
            <p>Your environmental impact this week</p>
          </div>
          <div class="content">
            <h2>Hi ${name},</h2>
            <p>Here's a summary of your amazing environmental contributions this week:</p>
            
            <div class="stats-grid">
              <div class="stat-card">
                <h3>${progressData.weeklyAchievements}</h3>
                <p>New Achievements</p>
              </div>
              <div class="stat-card">
                <h3>${progressData.totalEcoCoins}</h3>
                <p>Total EcoCoins</p>
              </div>
              <div class="stat-card">
                <h3>${progressData.carbonOffset} kg</h3>
                <p>CO₂ Offset</p>
              </div>
              <div class="stat-card">
                <h3>${progressData.treesPlanted}</h3>
                <p>Trees Planted</p>
              </div>
            </div>

            <h3>🎯 This Week's Highlights:</h3>
            <ul>
              <li>Completed ${progressData.completedLessons} environmental lessons</li>
              <li>Participated in ${progressData.challenges} sustainability challenges</li>
              <li>Recycled ${progressData.wasteRecycled} kg of waste</li>
              <li>Saved ${progressData.waterSaved} liters of water</li>
            </ul>

            <p>You're making a real difference! Keep up the excellent work in building a more sustainable future.</p>
          </div>
          <div class="footer">
            <p>Best regards,<br>The EcoLearn AI Team</p>
            <p><small>Together, we're creating positive environmental change! 🌍</small></p>
          </div>
        </div>
      </body>
      </html>
    `;
  }

  // Test email configuration
  async testConnection() {
    try {
      await this.transporter.verify();
      logger.info('✅ Email service connection verified');
      return true;
    } catch (error) {
      logger.error('❌ Email service connection failed:', error);
      return false;
    }
  }
}

module.exports = EmailService;