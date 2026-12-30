#pragma once

#include "CoreMinimal.h"

class ASiskinPawn;

// Moves the camera through a list of places without flight physics, to take pictures and to measure the frame rate.
// -SiskinTour=<file>: one place per line: x y z yaw pitch (m, deg, as in map/plan.py; yaw 0 = east, 90 = north).
// -TourHold=<frames per place>, default 1. -TourShots=<folder>: one picture for each place.
struct FSiskinTour
{
	explicit FSiskinTour(const FString& File);
	void Frame(ASiskinPawn& Pawn);

private:
	struct FPlace { FVector At; FRotator View; };
	TArray<FPlace> Places;
	TArray<float> Times;             // ms per frame, the first half of each stop left out
	FString Shots;
	int32 Hold = 1, Count = -240;    // the first 240 frames load textures and shaders
};
