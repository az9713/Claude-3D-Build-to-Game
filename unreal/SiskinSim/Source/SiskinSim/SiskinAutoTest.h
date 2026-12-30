#pragma once

#include "InputCoreTypes.h"

class ASiskinPawn;

// A test flight without a person: -SiskinAutoTest. It presses the real keys, checks numbers, logs lines that start with
// "SISKIN", and closes the game (exit code 0 = pass). With -SiskinShots=<folder> it also saves pictures.
struct FSiskinAutoTest
{
	explicit FSiskinAutoTest(ASiskinPawn& P);
	void Measure();                  // 120 times per second of flight
	void Frame();                    // once per frame, after the flight

private:
	bool Stage();                    // true: this stage is complete
	void Menu();                     // the flight time stands still in the menu, so this counts frames
	void Check(const TCHAR* What, double Got, double Low, double High);
	void Shot(const TCHAR* Name, double From);   // once, at this time in the stage or just after
	double Lean() const;

	ASiskinPawn& Pawn;
	TArray<FKey> Keys;               // keys to hold down now
	int32 StageNumber = 0, Failures = 0, Count = 0, Frames = 0;
	int32 MenuFrame = 0;
	int64 StageTick = 0, Decision = -1, MenuTick = 0, TourTick = 0;
	double TourAt = 0;
	double Seconds = 0;              // time in this stage
	double PeakLean = 0, LowZ = 0, HighZ = 0, Throttle = 0, Front = 0, Rear = 0, LastVz = 0, StartWall = 0;
	FVector At = FVector::ZeroVector, Blade[4];
	FRotator Heading = FRotator::ZeroRotator;
	FString Shots;
	TSet<FString> Taken;
	bool bNewStage = true, bSpinChecked = false, bChaseChecked = false;
};
