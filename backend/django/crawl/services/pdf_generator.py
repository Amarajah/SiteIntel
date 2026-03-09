"""
PDF Report Generator for SiteIntel
Generates 5-page professional SEO analysis reports
"""

from io import BytesIO
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.graphics.shapes import Drawing, Circle as GraphicsCircle, String as GraphicsString


class PDFReportGenerator:
    """Generates professional 5-page PDF reports for crawl results"""
    
    # SiteIntel brand colors
    NAVY_BLUE = colors.HexColor('#1e3a8a')
    GRAY_DARK = colors.HexColor('#374151')
    GRAY_MEDIUM = colors.HexColor('#6b7280')
    GRAY_LIGHT = colors.HexColor('#9ca3af')
    GRAY_BG = colors.HexColor('#f3f4f6')
    SUCCESS = colors.HexColor('#10b981')
    WARNING = colors.HexColor('#f59e0b')
    DANGER = colors.HexColor('#ef4444')
    
    def __init__(self, crawl_data, insights_data, pages_data):
        """
        Initialize with crawl results data
        
        Args:
            crawl_data: CrawlSession data (domain, dates, etc)
            insights_data: Insights data (summary, opportunities, classified pages)
            pages_data: List of all pages
        """
        self.crawl = crawl_data
        self.insights = insights_data
        self.pages = pages_data
        
        # Setup styles
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _setup_custom_styles(self):
        """Create custom paragraph styles"""
        # Brand name (top left - dashboard size)
        self.styles.add(ParagraphStyle(
            name='BrandName',
            parent=self.styles['Heading1'],
            fontSize=18,
            textColor=self.NAVY_BLUE,
            spaceAfter=0,
            alignment=TA_LEFT,
            fontName='Helvetica-Bold'
        ))
        
        # Cover title (center)
        self.styles.add(ParagraphStyle(
            name='CoverTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            textColor=self.GRAY_DARK,
            spaceAfter=0,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        # Domain label
        self.styles.add(ParagraphStyle(
            name='DomainLabel',
            parent=self.styles['Heading2'],
            fontSize=14,
            textColor=self.GRAY_DARK,
            spaceAfter=5,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        # Domain value
        self.styles.add(ParagraphStyle(
            name='DomainValue',
            parent=self.styles['Heading2'],
            fontSize=16,
            textColor=self.NAVY_BLUE,
            spaceAfter=0,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        # Page title
        self.styles.add(ParagraphStyle(
            name='PageTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            textColor=self.NAVY_BLUE,
            spaceAfter=15,
            fontName='Helvetica-Bold'
        ))
        
        # Section heading
        self.styles.add(ParagraphStyle(
            name='SectionHeading',
            parent=self.styles['Heading2'],
            fontSize=13,
            textColor=self.NAVY_BLUE,
            spaceAfter=10,
            spaceBefore=15,
            fontName='Helvetica-Bold'
        ))
        
        # Body text
        self.styles.add(ParagraphStyle(
            name='CustomBody',
            parent=self.styles['BodyText'],
            fontSize=10,
            textColor=self.GRAY_DARK,
            leading=14,
            spaceAfter=5
        ))
        
        # Large body text
        self.styles.add(ParagraphStyle(
            name='LargeBody',
            parent=self.styles['BodyText'],
            fontSize=11,
            textColor=self.GRAY_DARK,
            leading=16,
            spaceAfter=8
        ))
        
        # Small text
        self.styles.add(ParagraphStyle(
            name='SmallText',
            parent=self.styles['BodyText'],
            fontSize=9,
            textColor=self.GRAY_MEDIUM,
            alignment=TA_CENTER
        ))
        
        # Opportunity title
        self.styles.add(ParagraphStyle(
            name='OpportunityTitle',
            parent=self.styles['Heading3'],
            fontSize=11,
            textColor=self.NAVY_BLUE,
            fontName='Helvetica-Bold',
            spaceAfter=4
        ))
        
        # Opportunity body
        self.styles.add(ParagraphStyle(
            name='OpportunityBody',
            parent=self.styles['BodyText'],
            fontSize=9,
            textColor=self.GRAY_DARK,
            leading=13,
            spaceAfter=3,
            leftIndent=10
        ))
    
    def generate(self):
        """Generate PDF and return as BytesIO"""
        buffer = BytesIO()
        
        # Create PDF document with optimized margins
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            rightMargin=0.9*inch,
            leftMargin=0.9*inch,
            topMargin=0.8*inch,
            bottomMargin=0.7*inch,
        )
        
        # Build content
        story = []
        
        # Page 1: Cover Page
        story.extend(self._build_cover_page())
        story.append(PageBreak())
        
        # Page 2: Executive Summary
        story.extend(self._build_executive_summary())
        story.append(PageBreak())
        
        # Page 3: Quality Distribution
        story.extend(self._build_quality_distribution())
        story.append(PageBreak())
        
        # Page 4: Top Opportunities (Detailed)
        story.extend(self._build_opportunities_detailed())
        story.append(PageBreak())
        
        # Page 5: Sample Pages
        story.extend(self._build_sample_pages())
        
        # Build PDF
        doc.build(story, onFirstPage=self._add_footer, onLaterPages=self._add_footer)
        
        buffer.seek(0)
        return buffer
    
    def _add_footer(self, canvas, doc):
        """Add footer to each page"""
        canvas.saveState()
        canvas.setFont('Helvetica', 9)
        canvas.setFillColor(self.GRAY_LIGHT)
        
        # Page number
        page_num = canvas.getPageNumber()
        text = f"Generated by SiteIntel | Page {page_num} of 5 | {datetime.now().strftime('%B %d, %Y')}"
        canvas.drawCentredString(4.25*inch, 0.5*inch, text)
        
        canvas.restoreState()
    
    def _build_cover_page(self):
        """Build Page 1: Professional Cover Page with enhanced design"""
        story = []
        
       # Header: SiteIntel on top, SEO Analysis Report below (centered)
        story.append(Paragraph("SiteIntel", self.styles['BrandName']))
        story.append(Spacer(1, 0.15*inch))
        story.append(Paragraph("SEO Analysis Report", self.styles['CoverTitle']))
                
        story.append(Spacer(1, 0.6*inch))

        # Domain section with reduced spacing
        domain_label = Paragraph("Domain:", self.styles['DomainLabel'])
        domain_value = Paragraph(
            f"<b>{self.crawl.get('domain', 'N/A')}</b>",
            self.styles['DomainValue']
        )
        
        story.append(domain_label)
        story.append(Spacer(1, 0.05*inch))
        story.append(domain_value)
        story.append(Spacer(1, 0.08*inch))
        
        # Analysis date
        date_text = f"<font size=10 color='#{self.GRAY_MEDIUM.hexval()[2:]}'>Analysis Date: {datetime.now().strftime('%B %d, %Y')}</font>"
        story.append(Paragraph(date_text, ParagraphStyle(name='DateStyle', alignment=TA_CENTER)))
        
        story.append(Spacer(1, 0.5*inch))
        
        # "Overall Score" label above badge**
        score_label = Paragraph(
            "<font size=12 color='#374151'><b>Overall Score</b></font>",
            ParagraphStyle(name='ScoreLabel', alignment=TA_CENTER)
        )
        story.append(score_label)
        story.append(Spacer(1, 0.15*inch))
        
        # Enhanced CIRCULAR quality score badge with outer ring**
        quality_score = self._extract_quality_score(self.insights.get('executive_summary', ''))
        band = self._get_quality_band(quality_score)
        band_color = self._get_band_color(band)
        
        # Create circular badge with outer ring effect
        d = Drawing(6.5*inch, 2.7*inch)
        
        # Outer ring (subtle accent)
        outer_ring = GraphicsCircle(
            3.25*inch, 1.35*inch, 1.35*inch,
            fillColor=None,
            strokeColor=self.NAVY_BLUE,
            strokeWidth=1.5
        )
        d.add(outer_ring)
        
        # Inner circle (colored score badge)
        inner_circle = GraphicsCircle(
            3.25*inch, 1.35*inch, 1.15*inch,
            fillColor=band_color,
            strokeColor=self.NAVY_BLUE,
            strokeWidth=3
        )
        d.add(inner_circle)
        
        # Score text (large)
        score_text = GraphicsString(
            3.25*inch, 1.5*inch, f"{quality_score}",
            fontSize=48,
            fillColor=colors.white,
            textAnchor='middle',
            fontName='Helvetica-Bold'
        )
        d.add(score_text)
        
        # /100 text (smaller)
        max_text = GraphicsString(
            3.25*inch, 1.05*inch, "/100",
            fontSize=20,
            fillColor=colors.white,
            textAnchor='middle',
            fontName='Helvetica'
        )
        d.add(max_text)
        
        story.append(d)
        story.append(Spacer(1, 0.15*inch))
        
        # Quality band label below circle
        band_label = Paragraph(
            f"<font size=20 color='#{band_color.hexval()[2:]}'><b>{band}</b></font>",
            ParagraphStyle(name='BandLabel', alignment=TA_CENTER)
        )
        story.append(band_label)
        
        story.append(Spacer(1, 0.4*inch))
        
        # Professional Stats Cards with borders and background**
       
        quality_score = self._extract_quality_score(self.insights.get('executive_summary', ''))

        stats_data = [
            ['Metric', 'Value'],
            ['Pages Analyzed', str(self.crawl.get('pages_crawled', 0))],
            ['Opportunities Found', str(len(self.insights.get('opportunities', [])))],
            ['Average Quality Score', f'{quality_score}/100'],
            ['Crawl Duration', f'~{self._calculate_duration()} min'],
        ]

        stats_table = Table(stats_data, colWidths=[3.2*inch, 3.2*inch])
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.NAVY_BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 1), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 7),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), self.GRAY_DARK),
            ('GRID', (0, 0), (-1, -1), 1, self.GRAY_LIGHT),
        ]))

        story.append(stats_table)

        return story
        
    def _build_executive_summary(self):
        """Build Page 2: Executive Summary"""
        story = []
        
        story.append(Paragraph("Executive Summary", self.styles['PageTitle']))
        story.append(Spacer(1, 0.15*inch))
        
        # Full executive summary (not truncated!)
        summary_text = self.insights.get('executive_summary', 'No summary available')
        
        # Split into paragraphs for better readability
        paragraphs = summary_text.split('\n\n')
        for para in paragraphs:
            if para.strip():
                story.append(Paragraph(para.strip(), self.styles['LargeBody']))
                story.append(Spacer(1, 0.08*inch))
        
        story.append(Spacer(1, 0.15*inch))
        
        # Key Metrics Section
        story.append(Paragraph("Key Metrics", self.styles['SectionHeading']))
        
        quality_score = self._extract_quality_score(summary_text)
        
        metrics_data = [
            ['Metric', 'Value', 'Status'],
            ['Pages Crawled', str(self.crawl.get('pages_crawled', 0)), '✓'],
            ['Average Quality Score', f'{quality_score}/100', self._get_quality_band(quality_score)],
            ['Opportunities Found', str(len(self.insights.get('opportunities', []))), 
             '⚠' if len(self.insights.get('opportunities', [])) > 3 else '✓'],
            ['Pages Analyzed', str(len(self.insights.get('classified_pages', []))), '✓'],
        ]
        
        metrics_table = Table(metrics_data, colWidths=[2.6*inch, 1.6*inch, 1.5*inch])
        metrics_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.NAVY_BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 1), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 7),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), self.GRAY_DARK),
            ('GRID', (0, 0), (-1, -1), 1, self.GRAY_LIGHT),
        ]))
        
        story.append(metrics_table)
        
        return story
    
    def _build_quality_distribution(self):
        """Build Page 3: Quality Distribution & Insights"""
        story = []
        
        story.append(Paragraph("Quality Score Distribution", self.styles['PageTitle']))
        story.append(Spacer(1, 0.15*inch))
        
        # Calculate distribution
        distribution = self._calculate_quality_distribution()
        total_pages = sum(distribution.values())
        
        # Distribution table with percentages and visual bars
        dist_data = [['Quality Band', 'Pages', 'Percentage', 'Visual']]
        
        for band in ['Excellent', 'Good', 'Needs Work', 'Poor']:
            count = distribution.get(band, 0)
            percentage = (count / total_pages * 100) if total_pages > 0 else 0
            bar = '█' * int(percentage / 5)  # Visual bar (each █ = 5%)
            
            dist_data.append([
                band,
                str(count),
                f"{percentage:.1f}%",
                bar
            ])
        
        dist_table = Table(dist_data, colWidths=[1.5*inch, 1*inch, 1*inch, 2.2*inch])
        dist_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), self.NAVY_BLUE),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
            ('ALIGN', (1, 0), (2, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('FONTSIZE', (0, 1), (-1, -1), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('TOPPADDING', (0, 1), (-1, -1), 7),
            ('BOTTOMPADDING', (0, 1), (-1, -1), 7),
            ('BACKGROUND', (0, 1), (-1, -1), colors.white),
            ('TEXTCOLOR', (0, 1), (-1, -1), self.GRAY_DARK),
            ('GRID', (0, 0), (-1, -1), 1, self.GRAY_LIGHT),
            # Color code the bands
            ('TEXTCOLOR', (0, 1), (0, 1), self.SUCCESS),
            ('TEXTCOLOR', (0, 2), (0, 2), self.NAVY_BLUE),
            ('TEXTCOLOR', (0, 3), (0, 3), self.WARNING),
            ('TEXTCOLOR', (0, 4), (0, 4), self.DANGER),
        ]))
        
        story.append(dist_table)
        story.append(Spacer(1, 0.2*inch))
        
        # Key Insights section
        story.append(Paragraph("Key Insights", self.styles['SectionHeading']))
        
        # Generate insights based on distribution
        insights = []
        
        excellent_pct = (distribution.get('Excellent', 0) / total_pages * 100) if total_pages > 0 else 0
        poor_pct = (distribution.get('Poor', 0) / total_pages * 100) if total_pages > 0 else 0
        
        if excellent_pct > 50:
            insights.append(f"✓ Strong foundation: {excellent_pct:.0f}% of your pages score excellent quality.")
        elif excellent_pct > 25:
            insights.append(f"✓ Good baseline: {excellent_pct:.0f}% of pages achieve excellent quality scores.")
        else:
            insights.append(f"⚠ Opportunity: Only {excellent_pct:.0f}% of pages reach excellent quality. Focus on improving top-performing pages first.")
        
        if poor_pct > 20:
            insights.append(f"⚠ Priority action needed: {poor_pct:.0f}% of pages have poor quality scores and require immediate attention.")
        elif poor_pct > 0:
            insights.append(f"⚠ {distribution.get('Poor', 0)} pages need significant improvement to meet quality standards.")
        
        needs_work = distribution.get('Needs Work', 0)
        if needs_work > 0:
            insights.append(f"→ {needs_work} pages are close to good quality and can be improved with moderate effort.")
        
        # Display insights with reduced spacing
        for insight in insights:
            story.append(Paragraph(insight, self.styles['CustomBody']))
            story.append(Spacer(1, 0.06*inch))
        
        story.append(Spacer(1, 0.15*inch))
        
        # Top Issues Summary
        story.append(Paragraph("Most Common Issues", self.styles['SectionHeading']))
        
        # Extract top issues from classified pages
        all_issues = []
        for page in self.insights.get('classified_pages', []):
            all_issues.extend(page.get('seo_issues', []))
        
        # Count issue frequency
        from collections import Counter
        issue_counts = Counter(all_issues)
        top_issues = issue_counts.most_common(5)
        
        if top_issues:
            issues_text = "<br/>".join([f"• {issue}: {count} pages" for issue, count in top_issues])
            story.append(Paragraph(issues_text, self.styles['CustomBody']))
        else:
            story.append(Paragraph("No significant issues detected.", self.styles['CustomBody']))
        
        return story
    
    def _build_opportunities_detailed(self):
        """Build Page 4: Top Opportunities with Full Details"""
        story = []
        
        story.append(Paragraph("Top SEO Opportunities", self.styles['PageTitle']))
        story.append(Paragraph(
            "Prioritized action items to improve your site's search performance",
            self.styles['CustomBody']
        ))
        story.append(Spacer(1, 0.15*inch))
        
        opportunities = self.insights.get('opportunities', [])[:5]
        
        if not opportunities:
            story.append(Paragraph("No opportunities identified. Your site is performing well!", self.styles['LargeBody']))
            return story
        
        for idx, opp in enumerate(opportunities, 1):
            # Priority badge and title
            priority_color = self.DANGER if idx <= 2 else self.WARNING if idx <= 4 else self.NAVY_BLUE
            
            title_text = f"<font color='#{priority_color.hexval()[2:]}'><b>#{idx}</b></font> {opp.get('title', 'Unknown')}"
            story.append(Paragraph(title_text, self.styles['OpportunityTitle']))
            
            # Metadata row (more compact)
            impact = opp.get('impact', 'N/A')
            effort = opp.get('effort', 'N/A')
            affected = opp.get('affected_pages', 0)
            percentage = opp.get('percentage', 0)
            
            meta_text = f"<b>Impact:</b> {impact} | <b>Effort:</b> {effort} | <b>Affected:</b> {affected} pages ({percentage:.0f}%)"
            story.append(Paragraph(meta_text, self.styles['OpportunityBody']))
            
            story.append(Spacer(1, 0.05*inch))
            
            # Recommendation (the most important part!)
            recommendation = opp.get('recommendation', 'No recommendation available')
            story.append(Paragraph(f"<b>Recommendation:</b>", self.styles['OpportunityBody']))
            story.append(Paragraph(recommendation, self.styles['OpportunityBody']))
            
            # Spacing between opportunities (reduced)
            if idx < len(opportunities):
                story.append(Spacer(1, 0.12*inch))
                # Add separator line
                story.append(Paragraph("_" * 90, self.styles['SmallText']))
                story.append(Spacer(1, 0.12*inch))
        
        return story
    
    def _build_sample_pages(self):
        """Build Page 5: Sample Page Analysis"""
        story = []
        
        story.append(Paragraph("Sample Page Analysis", self.styles['PageTitle']))
        story.append(Paragraph(
            "Examples of your best and worst performing pages",
            self.styles['CustomBody']
        ))
        story.append(Spacer(1, 0.15*inch))
        
        classified_pages = self.insights.get('classified_pages', [])
        
        if not classified_pages:
            story.append(Paragraph("No classified pages available.", self.styles['CustomBody']))
            return story
        
        # Sort by quality score
        sorted_pages = sorted(classified_pages, key=lambda x: x.get('quality_score', 0), reverse=True)
        top_3 = sorted_pages[:3]
        bottom_3 = sorted_pages[-3:]
        
        # Top Performers
        story.append(Paragraph("✓ Top Performing Pages", self.styles['SectionHeading']))
        
        for idx, page in enumerate(top_3, 1):
            url = page.get('url', '')
            score = page.get('quality_score', 0)
            issues = page.get('seo_issues', [])
            
            # Truncate URL if too long
            display_url = url if len(url) < 65 else url[:62] + '...'
            
            page_text = f"""
            <b>{idx}. {display_url}</b><br/>
            <font color='#{self.SUCCESS.hexval()[2:]}'><b>Score: {score}/100</b></font><br/>
            Issues: {', '.join(issues[:2]) if issues else 'None detected'}
            """
            story.append(Paragraph(page_text, self.styles['CustomBody']))
            story.append(Spacer(1, 0.1*inch))
        
        story.append(Spacer(1, 0.2*inch))
        
        # Bottom Performers
        story.append(Paragraph("⚠ Pages Needing Attention", self.styles['SectionHeading']))
        
        for idx, page in enumerate(reversed(bottom_3), 1):
            url = page.get('url', '')
            score = page.get('quality_score', 0)
            issues = page.get('seo_issues', [])
            
            display_url = url if len(url) < 65 else url[:62] + '...'
            
            page_text = f"""
            <b>{idx}. {display_url}</b><br/>
            <font color='#{self.DANGER.hexval()[2:]}'><b>Score: {score}/100</b></font><br/>
            Issues: {', '.join(issues[:3]) if issues else 'Multiple issues detected'}
            """
            story.append(Paragraph(page_text, self.styles['CustomBody']))
        
        return story
    
    # Helper methods
    
    def _extract_quality_score(self, summary):
        """Extract quality score from executive summary text"""
        import re
        match = re.search(r'average quality score of (\d+)/100', summary)
        if match:
            return int(match.group(1))
        return 0
    
    def _get_quality_band(self, score):
        """Get quality band from score"""
        if score >= 90:
            return 'Excellent'
        elif score >= 80:
            return 'Good'
        elif score >= 60:
            return 'Needs Work'
        else:
            return 'Poor'
    
    def _get_band_color(self, band):
        """Get color for quality band"""
        colors_map = {
            'Excellent': self.SUCCESS,
            'Good': self.NAVY_BLUE,
            'Needs Work': self.WARNING,
            'Poor': self.DANGER
        }
        return colors_map.get(band, self.GRAY_LIGHT)
    
    def _calculate_quality_distribution(self):
        """Calculate quality band distribution from classified pages"""
        distribution = {
            'Excellent': 0,
            'Good': 0,
            'Needs Work': 0,
            'Poor': 0
        }
        
        classified_pages = self.insights.get('classified_pages', [])
        for page in classified_pages:
            score = page.get('quality_score', 0)
            band = self._get_quality_band(score)
            distribution[band] += 1
        
        return distribution
    
    def _calculate_duration(self):
        """Calculate actual analysis duration"""
        created_at = self.crawl.get('created_at')
        completed_at = self.crawl.get('completed_at') or self.crawl.get('updated_at')
        
        if created_at and completed_at:
            from datetime import datetime
            # Parse timestamps and calculate difference
            start = datetime.fromisoformat(str(created_at).replace('Z', '+00:00'))
            end = datetime.fromisoformat(str(completed_at).replace('Z', '+00:00'))
            duration_seconds = (end - start).total_seconds()
            return max(1, int(duration_seconds / 60))  # Convert to minutes
        
        # Fallback to estimate
        pages_count = self.crawl.get('pages_crawled', 0)
        return max(1, pages_count // 10)