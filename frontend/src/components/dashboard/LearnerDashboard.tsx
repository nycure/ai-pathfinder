"use client";

import React, { useMemo, useEffect, useState } from 'react';
import { useRoadmapStore } from '@/store/useRoadmapStore';
import { api } from '@/lib/api';
import { CohortResponse } from '@/lib/types';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Tooltip } from 'recharts';
import { Target, Trophy, Clock, Brain, CalendarPlus, RefreshCw, Loader2, Users } from 'lucide-react';

export function LearnerDashboard() {
  const { roadmap, profile, syncCalendar, recalibrateRoadmap, isLoading } = useRoadmapStore();
  const [cohortData, setCohortData] = useState<CohortResponse | null>(null);

  useEffect(() => {
    async function fetchCohort() {
      try {
        const data = await api.getMyCohort();
        setCohortData(data);
      } catch (err) {
        console.error("Failed to fetch cohort", err);
      }
    }
    if (roadmap) {
      fetchCohort();
    }
  }, [roadmap]);

  const analytics = useMemo(() => {
    if (!roadmap) return null;

    const totalNodes = roadmap.nodes.length;
    const completedNodes = roadmap.nodes.filter(n => n.data.status === 'completed').length;
    const progressPercent = totalNodes > 0 ? (completedNodes / totalNodes) * 100 : 0;

    // Dynamically group milestones by Phase Title
    const phaseMap: Record<string, { total: number; completed: number }> = {};

    roadmap.nodes.forEach(node => {
      const phaseName = node.data.phase_title || `Phase ${node.data.phase}`;
      if (!phaseMap[phaseName]) {
        phaseMap[phaseName] = { total: 0, completed: 0 };
      }
      phaseMap[phaseName].total += 1;
      if (node.data.status === 'completed') {
        phaseMap[phaseName].completed += 1;
      }
    });

    let radarData = Object.entries(phaseMap).map(([subject, stats]) => ({
      subject,
      A: stats.total > 0 ? Math.round((stats.completed / stats.total) * 100) : 0,
      fullMark: 100
    }));

    // If fewer than 3 dimensions, ensure minimum 4 axes for proper radar geometry
    if (radarData.length < 3) {
      const defaultDimensions = ['Foundations', 'Core Concepts', 'Applied Practice', 'Advanced Mastery'];
      radarData = defaultDimensions.map((subject, idx) => {
        const matching = radarData[idx];
        return matching || { subject, A: Math.round(progressPercent), fullMark: 100 };
      });
    }

    return {
      totalNodes,
      completedNodes,
      progressPercent,
      radarData
    };
  }, [roadmap]);

  if (!roadmap || !analytics) {
    return null;
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-6">
      {/* High Level Stats */}
      <Card className="col-span-1 md:col-span-2 bg-card border-border shadow-xs rounded-2xl">
        <CardHeader>
          <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
            <div>
              <CardTitle className="text-xl font-bold flex items-center gap-2 text-foreground">
                <Target className="w-5 h-5 text-foreground" />
                Path to: {roadmap.target_role}
              </CardTitle>
              <CardDescription className="text-xs text-muted-foreground mt-1">
                {roadmap.learner_summary}
              </CardDescription>
            </div>
            <div className="flex gap-2 shrink-0">
              <Button 
                variant="outline" 
                size="sm" 
                onClick={() => syncCalendar()}
                disabled={isLoading}
                className="text-xs border-border bg-card hover:bg-muted text-foreground"
              >
                <CalendarPlus className="w-3.5 h-3.5 mr-1.5" />
                Add to Calendar
              </Button>
              <Button 
                variant="outline" 
                size="sm" 
                onClick={() => recalibrateRoadmap()}
                disabled={isLoading}
                className="text-xs border-border bg-card hover:bg-muted text-foreground"
              >
                {isLoading ? <Loader2 className="w-3.5 h-3.5 mr-1.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5 mr-1.5" />}
                Recalibrate
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-6">
            <div className="flex flex-col gap-1 p-3 bg-muted/40 rounded-xl border border-border/60">
              <span className="text-[11px] text-muted-foreground uppercase tracking-wider flex items-center gap-1 font-medium">
                <Clock className="w-3 h-3"/> Weeks
              </span>
              <span className="text-xl font-bold text-foreground">{roadmap.total_estimated_weeks}</span>
            </div>
            <div className="flex flex-col gap-1 p-3 bg-muted/40 rounded-xl border border-border/60">
              <span className="text-[11px] text-muted-foreground uppercase tracking-wider flex items-center gap-1 font-medium">
                <Clock className="w-3 h-3"/> Hours
              </span>
              <span className="text-xl font-bold text-foreground">{roadmap.total_hours}</span>
            </div>
            <div className="flex flex-col gap-1 p-3 bg-muted/40 rounded-xl border border-border/60">
              <span className="text-[11px] text-muted-foreground uppercase tracking-wider flex items-center gap-1 font-medium">
                <Trophy className="w-3 h-3 text-foreground"/> Milestones
              </span>
              <span className="text-xl font-bold text-foreground">{analytics.completedNodes} / {analytics.totalNodes}</span>
            </div>
            <div className="flex flex-col gap-1 p-3 bg-muted/40 rounded-xl border border-border/60">
              <span className="text-[11px] text-muted-foreground uppercase tracking-wider flex items-center gap-1 font-medium">
                <Brain className="w-3 h-3 text-foreground"/> Pace
              </span>
              <span className="text-xl font-bold capitalize text-foreground">{profile?.learning_pace || 'Medium'}</span>
            </div>
          </div>

          <div className="space-y-2">
            <div className="flex justify-between text-xs font-semibold text-foreground">
              <span>Overall Curriculum Progress</span>
              <span>{Math.round(analytics.progressPercent)}%</span>
            </div>
            <Progress value={analytics.progressPercent} className="h-2 bg-muted rounded-full overflow-hidden">
              <div className="h-full bg-foreground rounded-full transition-all duration-500 ease-in-out" style={{ width: `${analytics.progressPercent}%` }} />
            </Progress>
          </div>
        </CardContent>
      </Card>

      {/* Radar Chart */}
      <Card className="col-span-1 bg-card border-border shadow-xs rounded-2xl">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
            Proficiency Distribution
          </CardTitle>
        </CardHeader>
        <CardContent className="h-[250px] w-full pt-0">
          <ResponsiveContainer width="100%" height="100%">
            <RadarChart cx="50%" cy="50%" outerRadius="70%" data={analytics.radarData}>
              <PolarGrid stroke="#DFD7CE" />
              <PolarAngleAxis dataKey="subject" tick={{ fill: '#6E6962', fontSize: 11 }} />
              <PolarRadiusAxis angle={30} domain={[0, 100]} tick={false} axisLine={false} />
              <Radar
                name="Proficiency"
                dataKey="A"
                stroke="#121212"
                fill="#121212"
                fillOpacity={0.12}
              />
              <Tooltip 
                contentStyle={{ backgroundColor: '#FFFFFF', borderColor: '#DFD7CE', borderRadius: '8px', color: '#121212' }}
                itemStyle={{ color: '#121212' }}
              />
            </RadarChart>
          </ResponsiveContainer>
        </CardContent>
      </Card>

      {/* Cohort Widget */}
      {cohortData && (
        <Card className="col-span-1 md:col-span-3 bg-card border-border shadow-xs rounded-2xl mt-4">
          <CardHeader>
            <CardTitle className="text-lg font-bold flex items-center gap-2 text-foreground">
              <Users className="w-5 h-5" />
              Active Peer Cohort: {cohortData.topic}
            </CardTitle>
            <CardDescription className="text-xs text-muted-foreground">
              Peers currently mastering the same concepts alongside you.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-col gap-3">
              {[...cohortData.members].sort((a, b) => b.progress - a.progress).map((member, i) => (
                <div key={i} className="flex items-center justify-between p-2 rounded-lg hover:bg-muted/30 transition-colors">
                  <div className="flex items-center gap-3">
                    <div className="w-7 h-7 rounded-full bg-foreground text-background flex items-center justify-center font-bold text-xs">
                      {member.username.substring(0, 2).toUpperCase()}
                    </div>
                    <span className={`text-xs font-medium ${member.is_me ? 'font-bold text-foreground' : 'text-foreground/90'}`}>
                      @{member.username} {member.is_me && '(You)'}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 w-1/3">
                    <Progress value={member.progress} className="h-1.5 flex-1 bg-muted rounded-full">
                      <div className="h-full bg-foreground rounded-full" style={{ width: `${member.progress}%` }} />
                    </Progress>
                    <span className="text-xs font-semibold w-10 text-right text-foreground">{member.progress}%</span>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
